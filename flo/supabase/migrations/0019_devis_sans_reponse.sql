-- FLO — Devis sans réponse : l'IA repère dans les e-mails envoyés les devis que le client n'a jamais commentés.
-- Ils arrivent dans À relancer (après 7 jours), avec le message de relance déjà écrit.
-- À coller dans Supabase > SQL Editor > Run (une seule fois, après 0018).

-- Le dossier Envoyés est aussi lu au fil de l'eau (nouveaux devis), comme la boîte de réception.
alter table public.mail_accounts add column sent_uid bigint, add column sent_validity bigint;

create or replace function public.mail_accounts_reset() returns trigger language plpgsql set search_path = '' as $$
begin
  if new.email is distinct from old.email or new.host is distinct from old.host then
    new.inbox_uid := null; new.uid_validity := null; new.sent_uid := null; new.sent_validity := null;
    new.backfill := null; new.last_sync := null; new.last_error := null;
  end if;
  return new;
end;
$$;

-- Devis envoyés par l'artisan. Réglé quand le client a répondu (answered_at) ou quand l'artisan le dit (closed_at).
create table public.quotes_sent (
  id uuid primary key default gen_random_uuid(),
  organization_id uuid not null references public.organizations (id) on delete cascade,
  customer_id uuid not null,
  sent_on date not null,
  subject text check (length(subject) <= 200),
  amount_cents int check (amount_cents between 0 and 1000000000),
  message_id text not null check (length(message_id) <= 300),
  answered_at timestamptz,
  closed_at timestamptz,
  created_at timestamptz not null default now(),
  unique (organization_id, message_id),
  foreign key (customer_id, organization_id) references public.customers (id, organization_id) on delete cascade
);
create index on public.quotes_sent (customer_id);
alter table public.quotes_sent enable row level security;
create policy "équipe lit les devis" on public.quotes_sent for select to authenticated using (public.is_member(organization_id));
create policy "équipe ajoute des devis" on public.quotes_sent for insert to authenticated with check (public.is_member(organization_id));
create policy "équipe règle les devis" on public.quotes_sent for update to authenticated using (public.is_member(organization_id)) with check (public.is_member(organization_id));
create policy "démo : pas d'ajout" on public.quotes_sent as restrictive for insert to authenticated with check (not public.is_demo_visit());
create policy "démo : pas de modification" on public.quotes_sent as restrictive for update to authenticated using (not public.is_demo_visit());

-- Ce que l'IA a tiré des e-mails (voir 0018), avec en plus :
--   kind 'devis'   : devis envoyé par l'artisan (objet, montant en centimes, answered = le client a déjà répondu) ;
--   kind 'contact' : un e-mail reçu de cette adresse, qui règle ses devis en attente envoyés avant.
-- Renvoie {"clients", "demandes", "entretiens", "devis"} : les devis comptés sont ceux encore sans réponse.
drop function public.mail_import(uuid, json);
create function public.mail_import(p_org uuid, p_items json) returns json
language plpgsql set search_path = '' as $$
declare
  it record; cust uuid; svc uuid; em text; ph text; n int;
  nc int := 0; nd int := 0; ne int := 0; nq int := 0;
begin
  select s.id into svc from public.services s
   where s.organization_id = p_org and s.repeat_months is not null and s.archived_at is null
   order by (s.name ilike '%entretien%') desc, s.created_at limit 1;

  for it in select * from json_to_recordset(p_items) as x(
    message_id text, date timestamptz, kind text, email text, phone text, first text, last text, address text,
    appareil text, resume text, a_repondre boolean, entretien boolean, done_on date,
    objet text, amount_cents int, answered boolean)
  loop
    continue when it.message_id is null or it.kind not in ('demande', 'intervention', 'devis', 'contact');
    em := nullif(lower(trim(coalesce(it.email, ''))), '');
    if em is not null and (length(em) > 254 or em !~ '^[^@[:space:]]+@[^@[:space:]]+\.[^@[:space:]]+$') then em := null; end if;

    if it.kind = 'contact' then
      update public.quotes_sent q set answered_at = coalesce(it.date, now())
        from public.customers c
       where q.organization_id = p_org and q.customer_id = c.id and lower(c.email) = em
         and q.answered_at is null and q.sent_on <= coalesce(it.date, now())::date;
      continue;
    end if;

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
    elsif it.kind = 'devis' then
      insert into public.quotes_sent (organization_id, customer_id, sent_on, subject, amount_cents, message_id, answered_at)
      values (p_org, cust, coalesce(least(it.date, now()), now())::date, nullif(left(trim(coalesce(it.objet, it.resume, '')), 200), ''),
              case when it.amount_cents between 0 and 1000000000 then it.amount_cents end, left(it.message_id, 300),
              case when coalesce(it.answered, false) then coalesce(it.date, now()) end)
      on conflict (organization_id, message_id) do nothing;
      get diagnostics n = row_count;
      if not coalesce(it.answered, false) then nq := nq + n; end if;
    end if;
  end loop;
  return json_build_object('clients', nc, 'demandes', nd, 'entretiens', ne, 'devis', nq);
end;
$$;
revoke execute on function public.mail_import(uuid, json) from public, anon;
grant execute on function public.mail_import(uuid, json) to authenticated;

-- Devis à relancer : envoyés il y a 7 à 120 jours, sans réponse du client, pas réglés, et pas de rendez-vous pris depuis.
-- Tourne avec les droits de l'utilisateur (RLS) : seulement son entreprise.
create function public.quotes_due() returns table (id uuid, customer_id uuid, sent_on date, subject text, amount_cents int)
language sql stable set search_path = '' as $$
  select q.id, q.customer_id, q.sent_on, q.subject, q.amount_cents
    from public.quotes_sent q
    join public.customers c on c.id = q.customer_id and c.archived_at is null
   where q.answered_at is null and q.closed_at is null
     and q.sent_on between current_date - 120 and current_date - 7
     and not exists (select 1 from public.appointments a where a.customer_id = q.customer_id
                      and a.status <> 'cancelled' and a.created_at >= q.sent_on)
   order by q.sent_on;
$$;
revoke execute on function public.quotes_due() from public, anon;
grant execute on function public.quotes_due() to authenticated;

notify pgrst, 'reload schema';
