-- FLO — L'IA lit la boîte mail de l'artisan et prépare tout : demandes à traiter, fiches clients, entretiens à prévoir.
-- La boîte est lue par le serveur de Flo (IMAP + mot de passe d'application, chiffré avec la clé MAIL_SECRET_KEY de Vercel),
-- le texte des e-mails est analysé par l'IA (clé IA_API_KEY de Vercel) ; Flo ne garde pas les e-mails, seulement ce qui en sort.
-- À coller dans Supabase > SQL Editor > Run (une seule fois, après 0017).

-- La boîte de chaque personne : elle seule voit la ligne (le mot de passe y est chiffré).
create table public.mail_accounts (
  id uuid primary key default gen_random_uuid(),
  organization_id uuid not null,
  user_id uuid not null,
  email text not null check (length(email) <= 254),
  host text not null check (host ~ '^[a-z0-9.-]{3,100}$'),
  secret text not null check (length(secret) <= 1000),
  inbox_uid bigint,             -- tri continu : dernier e-mail lu dans la boîte de réception
  uid_validity bigint,          -- change si la messagerie renumérote ses e-mails : on repart alors du dernier
  backfill jsonb,               -- rattrapage : e-mails restant à lire, compteurs
  last_sync timestamptz,
  last_error text check (length(last_error) <= 300),
  created_at timestamptz not null default now(),
  unique (organization_id, user_id),
  foreign key (organization_id, user_id) references public.memberships (organization_id, user_id) on delete cascade
);
alter table public.mail_accounts enable row level security;
create policy "chacun gère sa boîte mail" on public.mail_accounts
  for all to authenticated using (user_id = auth.uid() and public.is_member(organization_id))
  with check (user_id = auth.uid() and public.is_member(organization_id));
create policy "démo : pas d'ajout" on public.mail_accounts as restrictive for insert to authenticated with check (not public.is_demo_visit());
create policy "démo : pas de modification" on public.mail_accounts as restrictive for update to authenticated using (not public.is_demo_visit());
create policy "démo : pas de suppression" on public.mail_accounts as restrictive for delete to authenticated using (not public.is_demo_visit());

-- Autre boîte : on oublie où on en était.
create function public.mail_accounts_reset() returns trigger language plpgsql set search_path = '' as $$
begin
  if new.email is distinct from old.email or new.host is distinct from old.host then
    new.inbox_uid := null; new.uid_validity := null; new.backfill := null; new.last_sync := null; new.last_error := null;
  end if;
  return new;
end;
$$;
create trigger mail_accounts_reset before update of email, host on public.mail_accounts
  for each row execute function public.mail_accounts_reset();

-- Interventions faites avant Flo, retrouvées dans les e-mails (facture, attestation d'entretien…) :
-- elles comptent comme un « dernier passage » pour les entretiens à prévoir.
create table public.past_jobs (
  id uuid primary key default gen_random_uuid(),
  organization_id uuid not null references public.organizations (id) on delete cascade,
  customer_id uuid not null,
  service_id uuid not null,
  done_on date not null,
  message_id text not null check (length(message_id) <= 300),
  created_at timestamptz not null default now(),
  unique (organization_id, message_id),
  foreign key (customer_id, organization_id) references public.customers (id, organization_id) on delete cascade,
  foreign key (service_id, organization_id) references public.services (id, organization_id) on delete cascade
);
create index on public.past_jobs (customer_id);
alter table public.past_jobs enable row level security;
create policy "équipe lit les interventions passées" on public.past_jobs for select to authenticated using (public.is_member(organization_id));
create policy "équipe ajoute des interventions passées" on public.past_jobs for insert to authenticated with check (public.is_member(organization_id));
create policy "équipe supprime des interventions passées" on public.past_jobs for delete to authenticated using (public.is_member(organization_id));
create policy "démo : pas d'ajout" on public.past_jobs as restrictive for insert to authenticated with check (not public.is_demo_visit());
create policy "démo : pas de suppression" on public.past_jobs as restrictive for delete to authenticated using (not public.is_demo_visit());

-- Ce que l'IA a tiré des e-mails → fiches clients, demandes à traiter, interventions passées.
-- Tourne avec les droits de l'utilisateur (RLS) : seulement son entreprise, et rien en visite de démo.
-- p_items : [{message_id, date, kind ('demande' | 'intervention'), email, phone, first, last, address, appareil,
--             resume, a_repondre, entretien, done_on}]. Renvoie {"clients": n, "demandes": n, "entretiens": n}.
create function public.mail_import(p_org uuid, p_items json) returns json
language plpgsql set search_path = '' as $$
declare
  it record; cust uuid; svc uuid; em text; ph text; n int;
  nc int := 0; nd int := 0; ne int := 0;
begin
  -- Prestation périodique pour ranger les entretiens : celle qui s'appelle « entretien… » d'abord.
  select s.id into svc from public.services s
   where s.organization_id = p_org and s.repeat_months is not null and s.archived_at is null
   order by (s.name ilike '%entretien%') desc, s.created_at limit 1;

  for it in select * from json_to_recordset(p_items) as x(
    message_id text, date timestamptz, kind text, email text, phone text, first text, last text, address text,
    appareil text, resume text, a_repondre boolean, entretien boolean, done_on date)
  loop
    continue when it.message_id is null or it.kind not in ('demande', 'intervention');
    em := nullif(lower(trim(coalesce(it.email, ''))), '');
    if em is not null and (length(em) > 254 or em !~ '^[^@[:space:]]+@[^@[:space:]]+\.[^@[:space:]]+$') then em := null; end if;
    ph := nullif(left(trim(coalesce(it.phone, '')), 30), '');
    if ph is not null and ph !~ '^[0-9+(). -]{6,30}$' then ph := null; end if;
    continue when em is null and ph is null;

    cust := null;
    select c.id into cust from public.customers c
     where c.organization_id = p_org and ((em is not null and lower(c.email) = em) or (ph is not null and public.phone_key(c.phone) = public.phone_key(ph)))
     order by c.created_at limit 1;
    if cust is null then
      insert into public.customers (organization_id, kind, first_name, last_name, email, phone, address, notes)
      values (p_org, case when it.kind = 'intervention' then 'client' else 'prospect' end,
              nullif(left(trim(coalesce(it.first, '')), 80), ''), coalesce(nullif(left(trim(coalesce(it.last, '')), 80), ''), 'Contact e-mail'),
              em, ph, nullif(left(trim(coalesce(it.address, '')), 300), ''),
              case when nullif(trim(coalesce(it.appareil, '')), '') is not null then left('Appareil : ' || trim(it.appareil), 300) end)
      returning id into cust;
      nc := nc + 1;
    else
      -- Fiche existante : on complète seulement ce qui manque.
      update public.customers c set
        kind = case when it.kind = 'intervention' then 'client' else c.kind end,
        email = coalesce(c.email, em), phone = coalesce(c.phone, ph),
        address = coalesce(c.address, nullif(left(trim(coalesce(it.address, '')), 300), '')),
        notes = case when nullif(trim(coalesce(it.appareil, '')), '') is null or coalesce(c.notes, '') ilike '%' || trim(it.appareil) || '%' then c.notes
                     else left(concat_ws(E'\n', c.notes, 'Appareil : ' || trim(it.appareil)), 5000) end
       where c.id = cust;
    end if;

    if it.kind = 'demande' and coalesce(it.a_repondre, false) then
      insert into public.requests (organization_id, customer_id, source, message, message_id, created_at)
      values (p_org, cust, 'email', nullif(left(trim(coalesce(it.resume, '')), 5000), ''), left(it.message_id, 300), coalesce(least(it.date, now()), now()))
      on conflict (organization_id, message_id) where message_id is not null do nothing;
      get diagnostics n = row_count; nd := nd + n;
    elsif it.kind = 'intervention' and coalesce(it.entretien, false) and svc is not null
          and it.done_on between current_date - interval '3 years' and current_date then
      insert into public.past_jobs (organization_id, customer_id, service_id, done_on, message_id)
      values (p_org, cust, svc, it.done_on, left(it.message_id, 300))
      on conflict (organization_id, message_id) do nothing;
      get diagnostics n = row_count; ne := ne + n;
    end if;
  end loop;
  return json_build_object('clients', nc, 'demandes', nd, 'entretiens', ne);
end;
$$;
revoke execute on function public.mail_import(uuid, json) from public, anon;
grant execute on function public.mail_import(uuid, json) to authenticated;

-- ===== Entretiens à prévoir : le dernier passage compte aussi les interventions retrouvées dans les e-mails =====
create or replace function public.due_maintenance()
returns table (customer_id uuid, service_id uuid, last_day date, due_on date)
language sql stable set search_path = '' as $$
  with done as (
    select a.customer_id, a.service_id, a.starts_at as at from public.appointments a where a.status = 'confirmed' and a.starts_at < now()
    union all
    select p.customer_id, p.service_id, (p.done_on + time '12:00') at time zone o.timezone
      from public.past_jobs p join public.organizations o on o.id = p.organization_id
  ), last as (
    select d.customer_id, d.service_id, s.repeat_months, o.timezone as tz, max(d.at) as last_at
      from done d
      join public.services s on s.id = d.service_id and s.repeat_months is not null and s.archived_at is null
      join public.customers c on c.id = d.customer_id and c.archived_at is null
      join public.organizations o on o.id = s.organization_id
     group by d.customer_id, d.service_id, s.repeat_months, o.timezone
  )
  select l.customer_id, l.service_id, (l.last_at at time zone l.tz)::date,
         ((l.last_at at time zone l.tz) + make_interval(months => l.repeat_months))::date
    from last l
   where l.last_at + make_interval(months => l.repeat_months) <= now() + interval '30 days'
     and not exists (select 1 from public.appointments f
                      where f.customer_id = l.customer_id and f.service_id = l.service_id
                        and f.status <> 'cancelled' and f.starts_at >= now())
   order by 4;
$$;

create or replace function public.maintenance_sms_due(p_secret text)
returns table (customer_id uuid, service_id uuid, due_on date, last_day date, org_name text, slug text, service text, phone text)
language plpgsql stable security definer set search_path = '' as $$
begin
  perform public.cron_check(p_secret);
  return query
  with done as (
    select a.customer_id, a.service_id, a.starts_at as at from public.appointments a where a.status = 'confirmed' and a.starts_at < now()
    union all
    select p.customer_id, p.service_id, (p.done_on + time '12:00') at time zone o.timezone
      from public.past_jobs p join public.organizations o on o.id = p.organization_id
  ), last as (
    select d.customer_id, d.service_id, s.repeat_months, s.name as service, o.id as org, o.name as org_name, o.slug, o.timezone as tz, max(d.at) as last_at
      from done d
      join public.services s on s.id = d.service_id and s.repeat_months is not null and s.archived_at is null
      join public.customers c on c.id = d.customer_id and c.archived_at is null
      join public.organizations o on o.id = s.organization_id and o.sms_reminders and o.booking_enabled
     group by d.customer_id, d.service_id, s.repeat_months, s.name, o.id, o.name, o.slug, o.timezone
  )
  select l.customer_id, l.service_id, ((l.last_at at time zone l.tz) + make_interval(months => l.repeat_months))::date,
         (l.last_at at time zone l.tz)::date, l.org_name, l.slug, l.service, c.phone
    from last l
    join public.customers c on c.id = l.customer_id and c.phone is not null
   where l.last_at + make_interval(months => l.repeat_months) <= now() + interval '30 days'
     and l.last_at + make_interval(months => l.repeat_months) > now() - interval '60 days' -- pas les très vieux clients d'un import
     and not exists (select 1 from public.appointments f where f.customer_id = l.customer_id and f.service_id = l.service_id
                      and f.status <> 'cancelled' and f.starts_at >= now())
     and not exists (select 1 from public.maintenance_notices n where n.customer_id = l.customer_id and n.service_id = l.service_id
                      and n.due_on = ((l.last_at at time zone l.tz) + make_interval(months => l.repeat_months))::date)
   limit 1000;
end;
$$;
