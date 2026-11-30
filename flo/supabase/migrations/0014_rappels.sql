-- FLO — Rendez-vous : SMS de rappel la veille, point du matin par e-mail.
-- Deux tâches automatiques de Vercel (vercel.json, « crons ») appellent /api/cron/rappels (17 h) et /api/cron/matin (6 h).
-- Elles lisent toutes les entreprises par les fonctions ci-dessous, protégées par un secret (pas de clé de service).
-- À coller dans Supabase > SQL Editor > Run (une seule fois, après 0013).
-- Ensuite, lire le secret à mettre dans Vercel (variable CRON_SECRET) :   select cron_secret from public.flo_reglages;

alter table public.organizations
  add column phone text check (length(phone) <= 30),           -- donné aux clients dans les SMS (« Un empêchement ? Appelez le … »)
  add column sms_reminders boolean not null default true;      -- SMS de rappel la veille
alter table public.profiles add column morning_digest boolean not null default true; -- point du matin par e-mail
alter table public.appointments add column reminder_sent_at timestamptz;
alter table public.flo_reglages add column cron_secret text not null
  default replace(gen_random_uuid()::text, '-', '') || replace(gen_random_uuid()::text, '-', '');

-- Rendez-vous déplacé : un nouveau rappel partira pour la nouvelle date.
create function public.appointments_reset_reminder() returns trigger language plpgsql set search_path = '' as $$
begin
  if new.starts_at is distinct from old.starts_at then new.reminder_sent_at := null; end if;
  return new;
end;
$$;
create trigger appointments_reset_reminder before update of starts_at on public.appointments
  for each row execute function public.appointments_reset_reminder();

create function public.cron_check(p_secret text) returns void
language plpgsql stable security definer set search_path = '' as $$
begin
  if p_secret is null or p_secret is distinct from (select cron_secret from public.flo_reglages) then
    raise exception using errcode = '42501', message = 'secret invalide';
  end if;
end;
$$;

-- Rendez-vous confirmés de demain (heure de l'entreprise), pas encore rappelés, client avec téléphone.
create function public.reminders_due(p_secret text)
returns table (id uuid, org_name text, org_phone text, day date, start_time text, service text, phone text)
language plpgsql stable security definer set search_path = '' as $$
begin
  perform public.cron_check(p_secret);
  return query
  select a.id, o.name, o.phone, (a.starts_at at time zone o.timezone)::date, to_char(a.starts_at at time zone o.timezone, 'HH24:MI'), s.name, c.phone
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

create function public.reminders_sent(p_secret text, p_ids uuid[]) returns int
language plpgsql security definer set search_path = '' as $$
declare n int;
begin
  perform public.cron_check(p_secret);
  update public.appointments set reminder_sent_at = now() where id = any (p_ids) and reminder_sent_at is null;
  get diagnostics n = row_count;
  return n;
end;
$$;

-- Point du matin : pour chaque personne qui le veut, ses rendez-vous du jour et les demandes à traiter de l'entreprise.
-- Rien pour qui n'a ni rendez-vous ni demande, ni pour l'entreprise de démonstration.
create function public.morning_digest(p_secret text)
returns table (email text, first_name text, org_name text, day date, rdv json, new_requests int)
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
      (select count(*)::int from public.requests r where r.organization_id = o.id and r.status = 'new') as new_requests
      from public.memberships m
      join auth.users u on u.id = m.user_id
      join public.profiles p on p.id = m.user_id
      join public.organizations o on o.id = m.organization_id
     where p.morning_digest and u.email is not null
       and not exists (select 1 from public.memberships d where d.organization_id = o.id
                        and d.user_id = (select demo_user from public.flo_reglages))
  )
  select x.email, x.first_name, x.org_name, x.day, x.rdv, x.new_requests from x
   where x.rdv is not null or x.new_requests > 0;
end;
$$;

revoke execute on function public.cron_check(text) from public, anon, authenticated;
revoke execute on function public.reminders_due(text) from public;
revoke execute on function public.reminders_sent(text, uuid[]) from public;
revoke execute on function public.morning_digest(text) from public;
grant execute on function public.reminders_due(text) to anon;
grant execute on function public.reminders_sent(text, uuid[]) to anon;
grant execute on function public.morning_digest(text) to anon;
