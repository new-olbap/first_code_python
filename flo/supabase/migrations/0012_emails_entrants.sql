-- FLO — Demandes reçues automatiquement par e-mail.
-- Chaque entreprise a une adresse de réception <alias>@<domaine de Flo> (ex. martin@getflo.eu), créée toute seule.
-- L'artisan garde sa propre adresse : un filtre de sa messagerie envoie une copie des demandes de devis à cette adresse.
-- Cloudflare reçoit le mail, l'envoie à Flo (/api/inbound), qui appelle inbound_email() ci-dessous.
-- À coller dans Supabase > SQL Editor > Run (une seule fois, après 0011).
-- Ensuite, pour lire le secret à mettre dans Cloudflare :   select inbound_secret from public.flo_reglages;

-- Noms gardés pour l'éditeur (ses propres adresses) et pour les adresses techniques.
create function public.email_alias_reserved(a text) returns boolean language sql immutable set search_path = '' as $$
  select a = any (array['contact', 'support', 'alexandre', 'admin', 'administrateur', 'postmaster', 'abuse', 'hostmaster', 'webmaster',
    'noreply', 'no-reply', 'bonjour', 'hello', 'info', 'infos', 'flo', 'getflo', 'www', 'mail', 'email', 'factures', 'facturation',
    'compta', 'comptabilite', 'securite', 'security', 'dmarc', 'demo', 'test', 'aide', 'help', 'equipe', 'team', 'commercial', 'vente', 'ventes'])
$$;

alter table public.organizations
  add column email_alias text unique check (email_alias ~ '^[a-z0-9][a-z0-9-]{1,38}[a-z0-9]$' and not public.email_alias_reserved(email_alias)),
  -- Dernier e-mail de confirmation de Gmail (« Confirmation du transfert ») : code et lien, affichés dans Paramètres.
  add column inbound_notice jsonb,
  add column inbound_notice_at timestamptz;

alter table public.flo_reglages add column inbound_secret text not null
  default replace(gen_random_uuid()::text, '-', '') || replace(gen_random_uuid()::text, '-', '');

-- Une demande reçue par e-mail garde l'identifiant du message : le même e-mail reçu deux fois ne crée qu'une demande.
alter table public.requests add column message_id text check (length(message_id) <= 300);
create unique index requests_message_id on public.requests (organization_id, message_id) where message_id is not null;

-- Adresse courte tirée du nom : « Plomberie Martin » → martin ; déjà prise → martin-2.
create function public.default_email_alias(p_name text, p_id uuid) returns text
language plpgsql set search_path = '' as $$
declare base text; cand text; n int := 1;
begin
  select string_agg(w, '-' order by i) into base
    from unnest(string_to_array(public.slugify(p_name), '-')) with ordinality as t (w, i)
   where w <> all (array['plomberie', 'plombier', 'electricite', 'electricien', 'chauffage', 'chauffagiste', 'renovation', 'batiment',
     'sarl', 'sas', 'sasu', 'eurl', 'ei', 'ets', 'entreprise', 'societe', 'artisan', 'service', 'services', 'et', 'de', 'du', 'des', 'la', 'le', 'les', 'l', 'd']);
  base := trim(both '-' from left(coalesce(nullif(base, ''), public.slugify(p_name), ''), 30));
  if length(base) < 3 or public.email_alias_reserved(base) then base := 'flo-' || substr(md5(p_id::text), 1, 4); end if;
  cand := base;
  while exists (select 1 from public.organizations o where o.email_alias = cand and o.id <> p_id) loop
    n := n + 1; cand := base || '-' || n;
  end loop;
  return cand;
end;
$$;

-- shortcut: deux entreprises créées à la même seconde avec le même nom → la 2e échoue (adresse unique) ; il suffit de réessayer.
create function public.organizations_set_email_alias() returns trigger language plpgsql set search_path = '' as $$
begin
  if new.email_alias is null then new.email_alias := public.default_email_alias(new.name, new.id); end if;
  return new;
end;
$$;
create trigger organizations_email_alias before insert on public.organizations
  for each row execute function public.organizations_set_email_alias();

do $$ declare r record; begin
  for r in select id, name from public.organizations where email_alias is null order by created_at loop
    update public.organizations set email_alias = public.default_email_alias(r.name, r.id) where id = r.id;
  end loop;
end $$;

-- Organisation visée par une adresse de réception, si le secret de Cloudflare est le bon.
create function public.inbound_org(p_secret text, p_to text) returns uuid
language plpgsql stable security definer set search_path = '' as $$
declare org uuid;
begin
  if p_secret is null or p_secret is distinct from (select inbound_secret from public.flo_reglages) then
    raise exception using errcode = '42501', message = 'secret invalide';
  end if;
  select o.id into org from public.organizations o where o.email_alias = lower(split_part(split_part(p_to, '@', 1), '+', 1));
  return org;
end;
$$;

-- E-mail reçu : fiche client retrouvée (même e-mail ou téléphone) ou créée, puis demande « à traiter ».
-- p_email / p_first / p_last : l'expéditeur. p_alt_* : l'expéditeur cité dans le texte (« De : … »), utilisé quand
-- l'e-mail a été transféré à la main par quelqu'un de l'équipe. Renvoie ok, doublon, inconnu ou limite.
create function public.inbound_email(
  p_secret text, p_to text, p_message_id text, p_email text, p_first text, p_last text,
  p_alt_email text, p_alt_first text, p_alt_last text, p_phone text, p_message text
) returns text language plpgsql security definer set search_path = '' as $$
declare org uuid; em text; fn text; ln text; cust uuid; ph text := nullif(left(trim(coalesce(p_phone, '')), 30), '');
begin
  org := public.inbound_org(p_secret, p_to);
  if org is null then return 'inconnu'; end if;
  if p_message_id is not null and exists (select 1 from public.requests r where r.organization_id = org and r.message_id = left(p_message_id, 300)) then
    return 'doublon';
  end if;
  -- Anti-abus : 200 e-mails par jour et par entreprise au maximum.
  if (select count(*) from public.requests r where r.organization_id = org and r.source = 'email' and r.created_at > now() - interval '1 day') >= 200 then
    return 'limite';
  end if;

  em := nullif(lower(trim(coalesce(p_email, ''))), ''); fn := p_first; ln := p_last;
  -- Transféré à la main par un membre de l'équipe : le client est celui cité dans le texte.
  if em is not null and exists (select 1 from public.memberships m join auth.users u on u.id = m.user_id
                                 where m.organization_id = org and lower(u.email) = em) then
    em := nullif(lower(trim(coalesce(p_alt_email, ''))), ''); fn := p_alt_first; ln := p_alt_last;
    if em is not null and exists (select 1 from public.memberships m join auth.users u on u.id = m.user_id
                                   where m.organization_id = org and lower(u.email) = em) then
      em := null; fn := null; ln := null;
    end if;
  end if;
  if em is not null and (length(em) > 254 or em !~ '^[^@[:space:]]+@[^@[:space:]]+\.[^@[:space:]]+$') then em := null; end if;
  if ph is not null and ph !~ '^[0-9+(). -]{6,30}$' then ph := null; end if;

  if em is not null or ph is not null then
    select c.id into cust from public.customers c
     where c.organization_id = org and ((em is not null and lower(c.email) = em) or (ph is not null and public.phone_key(c.phone) = public.phone_key(ph)))
     order by c.created_at limit 1;
    if cust is null then
      insert into public.customers (organization_id, kind, first_name, last_name, email, phone)
      values (org, 'prospect', nullif(left(trim(coalesce(fn, '')), 80), ''),
              coalesce(nullif(left(trim(coalesce(ln, '')), 80), ''), 'Contact e-mail'), em, ph)
      returning id into cust;
    end if;
  end if;

  insert into public.requests (organization_id, customer_id, source, message, message_id)
  values (org, cust, 'email', nullif(left(trim(coalesce(p_message, '')), 5000), ''), left(p_message_id, 300))
  on conflict (organization_id, message_id) where message_id is not null do nothing;
  return 'ok';
end;
$$;

-- E-mail de confirmation de Gmail : code et lien gardés 7 jours pour la page Paramètres.
create function public.inbound_notice(p_secret text, p_to text, p_code text, p_link text) returns text
language plpgsql security definer set search_path = '' as $$
declare org uuid;
begin
  org := public.inbound_org(p_secret, p_to);
  if org is null then return 'inconnu'; end if;
  if length(p_link) > 1500 or p_link !~ '^https://(mail-settings|mail|isolated)\.google\.com/[^[:space:]"<>]+$' then p_link := null; end if;
  update public.organizations
     set inbound_notice = json_build_object('code', left(regexp_replace(coalesce(p_code, ''), '\D', '', 'g'), 20), 'link', p_link),
         inbound_notice_at = now()
   where id = org;
  return 'ok';
end;
$$;

revoke execute on function public.inbound_org(text, text) from public, anon, authenticated;
revoke execute on function public.inbound_email(text, text, text, text, text, text, text, text, text, text, text) from public;
revoke execute on function public.inbound_notice(text, text, text, text) from public;
grant execute on function public.inbound_email(text, text, text, text, text, text, text, text, text, text, text) to anon;
grant execute on function public.inbound_notice(text, text, text, text) to anon;
revoke execute on function public.default_email_alias(text, uuid) from public, anon, authenticated;
