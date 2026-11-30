-- FLO — Avis Google après l'intervention, annulation ou changement de créneau par le client, entretien annuel relancé par SMS.
-- Tout part de la tâche automatique de 17 h (/api/cron/rappels), par des fonctions protégées par le secret de 0014.
-- À coller dans Supabase > SQL Editor > Run (une seule fois, après 0014).

-- ===== Lien du client vers son rendez-vous : /rdv/<jeton> (court, pour tenir dans un SMS) =====
alter table public.appointments
  add column client_token text unique default substr(replace(gen_random_uuid()::text, '-', ''), 1, 12), -- 48 bits aléatoires
  add column cancelled_by_client_at timestamptz;
update public.appointments set client_token = substr(replace(gen_random_uuid()::text, '-', ''), 1, 12) where client_token is null;

-- Ce que voit le client sur sa page (rien d'autre : pas de notes, pas d'équipe).
create function public.client_appointment(p_token text) returns json
language sql stable security definer set search_path = '' as $$
  select json_build_object(
    'org', o.name, 'org_phone', o.phone, 'slug', o.slug, 'service', s.name, 'service_id', a.service_id,
    'day', (a.starts_at at time zone o.timezone)::date, 'time', to_char(a.starts_at at time zone o.timezone, 'HH24:MI'),
    'status', a.status, 'can_change', a.status <> 'cancelled' and a.starts_at > now() + interval '2 hours')
    from public.appointments a
    join public.organizations o on o.id = a.organization_id
    left join public.services s on s.id = a.service_id
   where p_token ~ '^[0-9a-f]{12}$' and a.client_token = p_token;
$$;

-- Le client annule (jusqu'à 2 h avant). L'artisan le voit dans l'agenda et dans son point du matin.
create function public.client_cancel(p_token text) returns boolean
language plpgsql security definer set search_path = '' as $$
begin
  update public.appointments set status = 'cancelled', cancelled_by_client_at = now()
   where p_token ~ '^[0-9a-f]{12}$' and client_token = p_token and status <> 'cancelled' and starts_at > now() + interval '2 hours';
  return found;
end;
$$;

revoke execute on function public.client_appointment(text) from public;
revoke execute on function public.client_cancel(text) from public;
grant execute on function public.client_appointment(text) to anon, authenticated;
grant execute on function public.client_cancel(text) to anon, authenticated;

-- Les rappels de la veille donnent aussi le jeton (lien « annuler ou déplacer » dans le SMS).
drop function public.reminders_due(text);
create function public.reminders_due(p_secret text)
returns table (id uuid, org_name text, org_phone text, day date, start_time text, service text, phone text, token text)
language plpgsql stable security definer set search_path = '' as $$
begin
  perform public.cron_check(p_secret);
  return query
  select a.id, o.name, o.phone, (a.starts_at at time zone o.timezone)::date, to_char(a.starts_at at time zone o.timezone, 'HH24:MI'), s.name, c.phone, a.client_token
    from public.appointments a
    join public.organizations o on o.id = a.organization_id
    join public.customers c on c.id = a.customer_id
    left join public.services s on s.id = a.service_id
   where a.status = 'confirmed' and a.reminder_sent_at is null and o.sms_reminders and c.phone is not null
     and (a.starts_at at time zone o.timezone)::date = (now() at time zone o.timezone)::date + 1
   order by a.starts_at
   limit 1000; -- shortcut: 1 000 rappels par jour au plus ; paginer au-delà
end;
$$;
revoke execute on function public.reminders_due(text) from public;
grant execute on function public.reminders_due(text) to anon;

-- ===== Avis Google : le soir de l'intervention, une seule fois par client =====
alter table public.organizations add column google_review_url text check (length(google_review_url) <= 300 and google_review_url ~ '^https://[^[:space:]]{4,}$');
alter table public.customers add column review_asked_at timestamptz;

create function public.reviews_due(p_secret text)
returns table (customer_id uuid, org_name text, review_url text, phone text, first_name text)
language plpgsql stable security definer set search_path = '' as $$
begin
  perform public.cron_check(p_secret);
  return query
  select distinct on (c.id) c.id, o.name, o.google_review_url, c.phone, c.first_name
    from public.appointments a
    join public.organizations o on o.id = a.organization_id
    join public.customers c on c.id = a.customer_id
   where a.status = 'confirmed' and a.ends_at <= now() and a.ends_at > now() - interval '1 day' -- terminé depuis le dernier passage
     and o.google_review_url is not null and o.sms_reminders and c.phone is not null and c.review_asked_at is null
   order by c.id
   limit 1000;
end;
$$;

create function public.reviews_sent(p_secret text, p_customers uuid[]) returns int
language plpgsql security definer set search_path = '' as $$
declare n int;
begin
  perform public.cron_check(p_secret);
  update public.customers set review_asked_at = now() where id = any (p_customers) and review_asked_at is null;
  get diagnostics n = row_count;
  return n;
end;
$$;

-- ===== Entretien annuel : SMS 30 jours avant l'échéance, une fois par échéance =====
create table public.maintenance_notices (
  customer_id uuid not null references public.customers (id) on delete cascade,
  service_id uuid not null references public.services (id) on delete cascade,
  due_on date not null,
  sent_at timestamptz not null default now(),
  primary key (customer_id, service_id, due_on)
);
alter table public.maintenance_notices enable row level security; -- aucune politique : seulement par les fonctions

-- Même règle que la page Relances (due_maintenance), pour toutes les entreprises.
create function public.maintenance_sms_due(p_secret text)
returns table (customer_id uuid, service_id uuid, due_on date, last_day date, org_name text, slug text, service text, phone text)
language plpgsql stable security definer set search_path = '' as $$
begin
  perform public.cron_check(p_secret);
  return query
  with last as (
    select a.customer_id, a.service_id, s.repeat_months, s.name as service, o.id as org, o.name as org_name, o.slug, o.timezone as tz, max(a.starts_at) as last_at
      from public.appointments a
      join public.services s on s.id = a.service_id and s.repeat_months is not null and s.archived_at is null
      join public.customers c on c.id = a.customer_id and c.archived_at is null
      join public.organizations o on o.id = a.organization_id and o.sms_reminders and o.booking_enabled
     where a.status = 'confirmed' and a.starts_at < now()
     group by a.customer_id, a.service_id, s.repeat_months, s.name, o.id, o.name, o.slug, o.timezone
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

create function public.maintenance_sms_sent(p_secret text, p_rows json) returns int
language plpgsql security definer set search_path = '' as $$
declare n int;
begin
  perform public.cron_check(p_secret);
  insert into public.maintenance_notices (customer_id, service_id, due_on)
  select r.customer_id, r.service_id, r.due_on from json_to_recordset(p_rows) as r(customer_id uuid, service_id uuid, due_on date)
  on conflict do nothing;
  get diagnostics n = row_count;
  return n;
end;
$$;

-- ===== Point du matin : les annulations faites par les clients depuis hier =====
drop function public.morning_digest(text);
create function public.morning_digest(p_secret text)
returns table (email text, first_name text, org_name text, day date, rdv json, new_requests int, cancelled json)
language plpgsql stable security definer set search_path = '' as $$
begin
  perform public.cron_check(p_secret);
  return query
  with x as (
    select u.email::text as email, p.first_name, o.name as org_name, (now() at time zone o.timezone)::date as day,
      (select json_agg(json_build_object(
                'time', to_char(a.starts_at at time zone o.timezone, 'HH24:MI'),
                'customer', nullif(trim(concat_ws(' ', c.first_name, c.last_name)), ''),
                'service', s.name, 'address', c.address, 'pending', a.status = 'pending') order by a.starts_at)
         from public.appointments a
         left join public.customers c on c.id = a.customer_id
         left join public.services s on s.id = a.service_id
        where a.organization_id = o.id and a.staff_id = m.user_id and a.status <> 'cancelled'
          and (a.starts_at at time zone o.timezone)::date = (now() at time zone o.timezone)::date) as rdv,
      (select count(*)::int from public.requests r where r.organization_id = o.id and r.status = 'new') as new_requests,
      (select json_agg(json_build_object(
                'day', (a.starts_at at time zone o.timezone)::date, 'time', to_char(a.starts_at at time zone o.timezone, 'HH24:MI'),
                'customer', nullif(trim(concat_ws(' ', c.first_name, c.last_name)), '')) order by a.starts_at)
         from public.appointments a
         left join public.customers c on c.id = a.customer_id
        where a.organization_id = o.id and a.staff_id = m.user_id and a.cancelled_by_client_at > now() - interval '1 day') as cancelled
      from public.memberships m
      join auth.users u on u.id = m.user_id
      join public.profiles p on p.id = m.user_id
      join public.organizations o on o.id = m.organization_id
     where p.morning_digest and u.email is not null
       and not exists (select 1 from public.memberships d where d.organization_id = o.id
                        and d.user_id = (select demo_user from public.flo_reglages))
  )
  select x.email, x.first_name, x.org_name, x.day, x.rdv, x.new_requests, x.cancelled from x
   where x.rdv is not null or x.new_requests > 0 or x.cancelled is not null;
end;
$$;

revoke execute on function public.reviews_due(text) from public;
revoke execute on function public.reviews_sent(text, uuid[]) from public;
revoke execute on function public.maintenance_sms_due(text) from public;
revoke execute on function public.maintenance_sms_sent(text, json) from public;
revoke execute on function public.morning_digest(text) from public;
grant execute on function public.reviews_due(text) to anon;
grant execute on function public.reviews_sent(text, uuid[]) to anon;
grant execute on function public.maintenance_sms_due(text) to anon;
grant execute on function public.maintenance_sms_sent(text, json) to anon;
grant execute on function public.morning_digest(text) to anon;
