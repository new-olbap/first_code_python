-- FLO — Connecter l'agenda existant de chaque personne (Google Agenda, iPhone, Outlook) par son lien iCal secret.
-- Flo y lit seulement les moments occupés (sans les titres) et ne les propose plus en réservation en ligne.
-- La lecture est faite par le serveur de Flo (src/lib/busy-sync.ts), protégée par le secret de 0014 (CRON_SECRET).
-- À coller dans Supabase > SQL Editor > Run (une seule fois, après 0016).

-- Le lien de chaque personne : lui seul le voit (il donne accès à tout son agenda).
create table public.calendar_sources (
  id uuid primary key default gen_random_uuid(),
  organization_id uuid not null,
  user_id uuid not null,
  url text not null check (url ~ '^https://' and length(url) <= 2000),
  last_sync timestamptz,
  last_error text check (length(last_error) <= 300),
  busy_count int,
  created_at timestamptz not null default now(),
  unique (organization_id, user_id),
  foreign key (organization_id, user_id) references public.memberships (organization_id, user_id) on delete cascade
);
alter table public.calendar_sources enable row level security;
create policy "chacun gère son agenda connecté" on public.calendar_sources
  for all to authenticated using (user_id = auth.uid() and public.is_member(organization_id))
  with check (user_id = auth.uid() and public.is_member(organization_id));
create policy "démo : pas d'ajout" on public.calendar_sources as restrictive for insert to authenticated with check (not public.is_demo_visit());
create policy "démo : pas de modification" on public.calendar_sources as restrictive for update to authenticated using (not public.is_demo_visit());
create policy "démo : pas de suppression" on public.calendar_sources as restrictive for delete to authenticated using (not public.is_demo_visit());

-- Lien changé : on relira tout de suite, et les anciens moments occupés disparaissent.
create function public.calendar_sources_reset() returns trigger language plpgsql set search_path = '' as $$
begin
  if new.url is distinct from old.url then new.last_sync := null; new.last_error := null; new.busy_count := null; end if;
  return new;
end;
$$;
create trigger calendar_sources_reset before update of url on public.calendar_sources
  for each row execute function public.calendar_sources_reset();

-- Les moments occupés (sans titre). L'équipe les voit dans l'agenda ; seule la fonction ci-dessous les écrit.
create table public.busy_blocks (
  id bigint generated always as identity primary key,
  source_id uuid not null references public.calendar_sources (id) on delete cascade,
  organization_id uuid not null,
  user_id uuid not null,
  starts_at timestamptz not null,
  ends_at timestamptz not null check (ends_at > starts_at)
);
create index on public.busy_blocks (user_id, starts_at);
create index on public.busy_blocks (source_id);
alter table public.busy_blocks enable row level security;
create policy "équipe voit les moments occupés" on public.busy_blocks
  for select to authenticated using (public.is_member(organization_id));

-- Agendas à relire (plus de 10 minutes), pour une entreprise donnée par son adresse de réservation ou son id.
create function public.busy_sources(p_secret text, p_slug text default null, p_org uuid default null)
returns table (id uuid, url text, timezone text)
language plpgsql stable security definer set search_path = '' as $$
begin
  perform public.cron_check(p_secret);
  return query
  select s.id, s.url, o.timezone
    from public.calendar_sources s join public.organizations o on o.id = s.organization_id
   where (o.slug = p_slug or o.id = p_org)
     and (s.last_sync is null or s.last_sync < now() - interval '10 minutes');
end;
$$;

-- Remplace les moments occupés d'un agenda (p_blocks : [{"s":"…","e":"…"}]), ou note l'erreur de lecture (les anciens restent).
create function public.busy_replace(p_secret text, p_source uuid, p_blocks json, p_error text default null) returns int
language plpgsql security definer set search_path = '' as $$
declare src public.calendar_sources; n int := 0;
begin
  perform public.cron_check(p_secret);
  select * into src from public.calendar_sources where id = p_source;
  if not found then return 0; end if;
  if p_error is not null then
    update public.calendar_sources set last_sync = now(), last_error = left(p_error, 300) where id = p_source;
    return 0;
  end if;
  delete from public.busy_blocks where source_id = p_source;
  insert into public.busy_blocks (source_id, organization_id, user_id, starts_at, ends_at)
  select p_source, src.organization_id, src.user_id, r.s, r.e
    from json_to_recordset(coalesce(p_blocks, '[]'::json)) as r(s timestamptz, e timestamptz)
   where r.e > r.s
   limit 5000;
  get diagnostics n = row_count;
  update public.calendar_sources set last_sync = now(), last_error = null, busy_count = n where id = p_source;
  return n;
end;
$$;

-- Moments occupés à afficher dans l'agenda, en heure locale, coupés par jour.
create function public.busy_agenda(p_from date, p_to date)
returns table (user_id uuid, day date, start_time text, end_time text)
language sql stable set search_path = '' as $$
  select b.user_id, d::date,
         to_char(greatest(b.starts_at at time zone o.timezone, d), 'HH24:MI'),
         case when b.ends_at at time zone o.timezone >= d + interval '1 day' then '24:00' else to_char(b.ends_at at time zone o.timezone, 'HH24:MI') end
    from public.busy_blocks b
    join public.organizations o on o.id = b.organization_id
    cross join lateral generate_series(greatest(p_from::timestamp, date_trunc('day', b.starts_at at time zone o.timezone)),
                                       least(p_to::timestamp, date_trunc('day', (b.ends_at at time zone o.timezone) - interval '1 second')), interval '1 day') d
   where b.ends_at > (p_from::timestamp at time zone o.timezone) and b.starts_at < ((p_to + 1)::timestamp at time zone o.timezone)
   order by 2, 3;
$$;

revoke execute on function public.busy_sources(text, text, uuid) from public;
revoke execute on function public.busy_replace(text, uuid, json, text) from public;
revoke execute on function public.busy_agenda(date, date) from public, anon;
grant execute on function public.busy_sources(text, text, uuid) to anon, authenticated;
grant execute on function public.busy_replace(text, uuid, json, text) to anon, authenticated;
grant execute on function public.busy_agenda(date, date) to authenticated;

-- ===== La réservation en ligne évite les moments occupés =====
create or replace function public.public_slots(p_slug text, p_service uuid, p_from date, p_days int)
returns table (slot_day date, slot_time text)
language plpgsql stable security definer set search_path = '' as $$
declare org uuid; tz text; dur int;
begin
  select o.id, o.timezone into org, tz from public.organizations o where o.slug = p_slug and o.booking_enabled;
  if org is null then return; end if;
  select s.duration_minutes into dur from public.services s where s.id = p_service and s.organization_id = org and s.archived_at is null;
  if dur is null then return; end if;
  return query
  with days as (
    select (p_from + g)::date as d from generate_series(0, least(greatest(p_days, 1), 31) - 1) g
     where p_from + g <= (now() at time zone tz)::date + 60
  ), cand as (
    select r.user_id, dd.d, ts as local_start
      from days dd
      join public.availability_rules r on r.organization_id = org and r.weekday = extract(isodow from dd.d)
     cross join lateral generate_series(dd.d + r.start_time, dd.d + r.end_time - make_interval(mins => dur), interval '30 minutes') ts
  )
  select distinct c.d, to_char(c.local_start, 'HH24:MI')
    from cand c
   where (c.local_start at time zone tz) > now() + interval '2 hours'
     and not exists (select 1 from public.time_off t
                      where t.organization_id = org and t.user_id = c.user_id and c.d between t.starts_on and t.ends_on)
     and not exists (select 1 from public.appointments a
                      where a.staff_id = c.user_id and a.status <> 'cancelled'
                        and tstzrange(a.starts_at, a.ends_at) && tstzrange(c.local_start at time zone tz, (c.local_start + make_interval(mins => dur)) at time zone tz))
     and not exists (select 1 from public.busy_blocks b -- occupé dans son agenda existant (Google, iPhone, Outlook)
                      where b.user_id = c.user_id and b.organization_id = org
                        and tstzrange(b.starts_at, b.ends_at) && tstzrange(c.local_start at time zone tz, (c.local_start + make_interval(mins => dur)) at time zone tz))
   order by 1, 2;
end;
$$;

create or replace function public.public_book(
  p_slug text, p_service uuid, p_date date, p_time text,
  p_first text, p_last text, p_phone text, p_email text, p_address text, p_message text
) returns uuid language plpgsql security definer set search_path = '' as $$
declare org uuid; tz text; dur int; s timestamptz; cust uuid; appt uuid; req uuid; staff uuid; em text; ph text;
  old_addr text; addr text := nullif(trim(coalesce(p_address, '')), ''); note text := nullif(trim(coalesce(p_message, '')), '');
begin
  select o.id, o.timezone into org, tz from public.organizations o where o.slug = p_slug and o.booking_enabled;
  if org is null then raise exception using errcode = 'P0002', message = 'page de réservation introuvable'; end if;

  em := nullif(lower(trim(coalesce(p_email, ''))), '');
  ph := nullif(trim(coalesce(p_phone, '')), '');
  if coalesce(trim(p_last), '') = '' or length(p_last) > 80 or length(coalesce(p_first, '')) > 80 then
    raise exception using errcode = '22023', message = 'nom'; end if;
  if ph is null or ph !~ '^[0-9+(). -]{6,30}$' then raise exception using errcode = '22023', message = 'téléphone'; end if;
  if em is not null and (length(em) > 254 or em !~ '^[^@[:space:]]+@[^@[:space:]]+\.[^@[:space:]]+$') then
    raise exception using errcode = '22023', message = 'e-mail'; end if;
  if length(coalesce(p_address, '')) > 300 or length(coalesce(p_message, '')) > 2000 then
    raise exception using errcode = '22023', message = 'texte trop long'; end if;

  -- Anti-abus : 30 réservations en ligne par heure et par entreprise au maximum.
  if (select count(*) from public.requests r where r.organization_id = org and r.source = 'booking' and r.created_at > now() - interval '1 hour') >= 30 then
    raise exception using errcode = 'FL002', message = 'trop de demandes'; end if;
  -- Le créneau doit faire partie de ceux proposés (horaires, absences, délai, chevauchements).
  if not exists (select 1 from public.public_slots(p_slug, p_service, p_date, 1) x where x.slot_day = p_date and x.slot_time = p_time) then
    raise exception using errcode = 'FL003', message = 'créneau indisponible'; end if;

  select sv.duration_minutes into dur from public.services sv where sv.id = p_service and sv.organization_id = org;
  s := (p_date + p_time::time) at time zone tz;

  -- Client déjà connu (même e-mail ou même téléphone) : on le réutilise sans modifier sa fiche.
  select c.id, c.address into cust, old_addr from public.customers c
   where c.organization_id = org and ((em is not null and lower(c.email) = em) or public.phone_key(c.phone) = public.phone_key(ph))
   order by c.created_at limit 1;
  if cust is null then
    insert into public.customers (organization_id, kind, first_name, last_name, phone, email, address)
    values (org, 'prospect', nullif(trim(p_first), ''), trim(p_last), ph, em, addr)
    returning id into cust;
  else
    if (select count(*) from public.requests r join public.appointments a on a.id = r.appointment_id
         where r.customer_id = cust and r.status = 'new' and a.starts_at > now()) >= 3 then
      raise exception using errcode = 'FL002', message = 'trop de demandes en attente pour ce contact';
    end if;
    -- La fiche n'est pas modifiée, mais une autre adresse d'intervention ne doit pas se perdre : elle va dans la note.
    if addr is not null and lower(addr) <> lower(coalesce(trim(old_addr), '')) then
      note := left(concat_ws(E'\n\n', 'Adresse indiquée : ' || addr, note), 2000);
    end if;
  end if;

  -- Première personne de l'équipe libre sur ce créneau.
  for staff in
    select r.user_id from public.availability_rules r
     where r.organization_id = org and r.weekday = extract(isodow from p_date)
       and r.start_time <= p_time::time and p_time::time + make_interval(mins => dur) <= r.end_time
       and not exists (select 1 from public.busy_blocks b -- pas une personne occupée dans son agenda existant
                        where b.user_id = r.user_id and b.organization_id = org
                          and tstzrange(b.starts_at, b.ends_at) && tstzrange(s, s + make_interval(mins => dur)))
     order by r.user_id
  loop
    begin
      insert into public.appointments (organization_id, customer_id, service_id, staff_id, starts_at, ends_at, status, notes)
      values (org, cust, p_service, staff, s, s + make_interval(mins => dur), 'pending', note)
      returning id into appt;
      exit;
    exception when exclusion_violation or sqlstate 'FL001' then null; -- déjà prise ou absente : personne suivante
    end;
  end loop;
  if appt is null then raise exception using errcode = 'FL003', message = 'créneau indisponible'; end if;

  -- Demande déjà ouverte sans créneau (e-mail, saisie) : elle reçoit le créneau choisi.
  update public.requests r
     set appointment_id = appt, message = left(concat_ws(E'\n\n', r.message, note), 5000)
   where r.id = (select x.id from public.requests x
                  where x.organization_id = org and x.customer_id = cust and x.status = 'new' and x.appointment_id is null
                  order by x.created_at desc limit 1)
  returning r.id into req;
  if req is null then
    insert into public.requests (organization_id, customer_id, appointment_id, source, message)
    values (org, cust, appt, 'booking', note)
    returning id into req;
  end if;
  return req;
end;
$$;
