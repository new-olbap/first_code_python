-- FLO — Synchronisation avec l'agenda du téléphone : un second lien avec les rendez-vous de toute l'équipe.
-- Le lien personnel ne montrait que les rendez-vous de la personne ; celui-ci montre aussi ceux des collègues, avec leur prénom.
-- Même jeton secret (l'équipe voit déjà tous les rendez-vous dans l'app) ; on choisit avec ?equipe=1 dans l'adresse.
-- À coller dans Supabase > SQL Editor > Run (une seule fois, après 0015).

drop function public.calendar_feed(uuid);
create function public.calendar_feed(p_token uuid, p_team boolean default false)
returns json language sql stable security definer set search_path = '' as $$
  select json_build_object(
    'name', o.name,
    'staff', coalesce(p.first_name, ''),
    'events', coalesce((
      select json_agg(json_build_object(
        'id', a.id, 'starts_at', a.starts_at, 'ends_at', a.ends_at, 'status', a.status, 'notes', a.notes,
        'service', s.name,
        'customer', nullif(trim(concat_ws(' ', c.first_name, c.last_name)), ''),
        'phone', c.phone, 'address', c.address,
        'staff', case when p_team then ps.first_name end
      ) order by a.starts_at)
      from public.appointments a
      left join public.services s on s.id = a.service_id
      left join public.customers c on c.id = a.customer_id
      left join public.profiles ps on ps.id = a.staff_id
      where a.organization_id = f.organization_id and (p_team or a.staff_id = f.user_id)
        and a.status <> 'cancelled'
        and a.starts_at >= now() - interval '60 days' and a.starts_at < now() + interval '366 days'
    ), '[]'::json)
  )
  from public.calendar_feeds f
  join public.organizations o on o.id = f.organization_id
  left join public.profiles p on p.id = f.user_id
  where f.token = p_token;
$$;
revoke execute on function public.calendar_feed(uuid, boolean) from public;
grant execute on function public.calendar_feed(uuid, boolean) to anon, authenticated;
