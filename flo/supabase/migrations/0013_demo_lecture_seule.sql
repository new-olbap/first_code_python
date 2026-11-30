-- FLO — Démo publique en lecture seule : le bouton « Voir la démo » du site connecte le visiteur au compte de
-- démonstration (Thomas, Plomberie Martin). Sa session est marquée « visite », et la base refuse alors tout ajout,
-- modification ou suppression. Les autres sessions du compte (vos démos en vrai, scripts/demo.mjs) gardent tous les droits.
-- À coller dans Supabase > SQL Editor > Run (une seule fois, après 0012).

alter table public.flo_reglages add column demo_user uuid references auth.users (id) on delete set null;
update public.flo_reglages set demo_user = (select u.id from auth.users u where lower(u.email) = 'ddmpalexandre+demo@gmail.com');

-- Sessions ouvertes par le bouton « Voir la démo » (identifiant de session du jeton Supabase).
create table public.demo_sessions (
  session_id uuid primary key,
  created_at timestamptz not null default now()
);
alter table public.demo_sessions enable row level security; -- aucune politique : seulement par les fonctions ci-dessous

create function public.is_demo_visit() returns boolean
language sql stable security definer set search_path = '' as $$
  select exists (select 1 from public.demo_sessions d
                  where d.session_id = (nullif(auth.jwt() ->> 'session_id', ''))::uuid);
$$;

-- Appelée par /demo juste après la connexion : marque la session en cours comme visite.
create function public.demo_mark_session() returns void
language plpgsql security definer set search_path = '' as $$
declare sid uuid := (nullif(auth.jwt() ->> 'session_id', ''))::uuid;
begin
  if auth.uid() is null or sid is null or auth.uid() is distinct from (select demo_user from public.flo_reglages) then
    raise exception using errcode = '42501', message = 'réservé au compte de démonstration';
  end if;
  insert into public.demo_sessions (session_id) values (sid) on conflict do nothing;
  delete from public.demo_sessions where created_at < now() - interval '90 days';
end;
$$;

revoke execute on function public.is_demo_visit() from public, anon;
revoke execute on function public.demo_mark_session() from public, anon;
grant execute on function public.is_demo_visit() to authenticated;
grant execute on function public.demo_mark_session() to authenticated;

-- Politiques « restrictives » : elles s'ajoutent aux autres (ET) et bloquent seulement les sessions de visite.
do $$
declare t text;
begin
  foreach t in array array['organizations', 'profiles', 'memberships', 'customers', 'services', 'availability_rules',
                           'time_off', 'appointments', 'requests', 'invitations'] loop
    execute format('create policy "démo : pas d''ajout" on public.%I as restrictive for insert to authenticated with check (not public.is_demo_visit())', t);
    execute format('create policy "démo : pas de modification" on public.%I as restrictive for update to authenticated using (not public.is_demo_visit())', t);
    execute format('create policy "démo : pas de suppression" on public.%I as restrictive for delete to authenticated using (not public.is_demo_visit())', t);
  end loop;
end $$;

-- Fonctions qui écrivent avec leurs propres droits (SECURITY DEFINER) : la politique ne les arrête pas, on vérifie ici.
create or replace function public.delete_my_account() returns void
language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); m public.memberships;
begin
  if me is null then raise exception using errcode = '42501', message = 'non connecté'; end if;
  if public.is_demo_visit() then raise exception using errcode = '42501', message = 'démo en lecture seule'; end if;
  select * into m from public.memberships where user_id = me limit 1;
  if found then
    if not exists (select 1 from public.memberships x where x.organization_id = m.organization_id and x.user_id <> me) then
      delete from public.organizations where id = m.organization_id; -- seule : tout part avec le compte
    elsif m.role = 'owner' and not exists (select 1 from public.memberships x where x.organization_id = m.organization_id and x.user_id <> me and x.role = 'owner') then
      raise exception using errcode = 'FL006', message = 'nommez un autre propriétaire avant de supprimer votre compte';
    elsif exists (select 1 from public.appointments a where a.staff_id = me and a.organization_id = m.organization_id) then
      raise exception using errcode = 'FL007', message = 'réattribuez vos rendez-vous avant de supprimer votre compte';
    end if;
  end if;
  delete from auth.users where id = me; -- profil et appartenance supprimés en cascade
end;
$$;

-- Un visiteur ne peut pas changer le lien d'agenda du vrai compte (il casserait sa synchro).
create or replace function public.my_calendar_token(p_reset boolean default false)
returns uuid language plpgsql security definer set search_path = '' as $$
declare org uuid; tok uuid;
begin
  if auth.uid() is null then raise exception using errcode = '42501', message = 'non connecté'; end if;
  if p_reset and public.is_demo_visit() then raise exception using errcode = '42501', message = 'démo en lecture seule'; end if;
  -- shortcut: une seule entreprise par utilisateur (comme dans l'app).
  select m.organization_id into org from public.memberships m where m.user_id = auth.uid() limit 1;
  if org is null then raise exception using errcode = '42501', message = 'aucune entreprise'; end if;
  insert into public.calendar_feeds as f (organization_id, user_id) values (org, auth.uid())
  on conflict (organization_id, user_id) do update set token = case when p_reset then gen_random_uuid() else f.token end
  returning f.token into tok;
  return tok;
end;
$$;
