-- Test de l'agenda existant connecté : à coller dans Supabase > SQL Editor > Run APRÈS la migration 0017.
-- Tout le test s'annule à la fin. Résultat attendu : « OK : agenda existant vérifié ».
do $test$
declare
  alice constant uuid := '00000000-0000-0000-0000-0000000000a7';
  bob   constant uuid := '00000000-0000-0000-0000-0000000000b7';
  s constant text := repeat('cd', 32);
  lundi constant date := (date_trunc('week', now() at time zone 'Europe/Paris') + interval '7 days')::date;
  a uuid; slug_a text; svc uuid; src uuid; r uuid; n int;
begin
  delete from auth.users where id in (alice, bob);
  begin
    insert into auth.users (id, email) values (alice, 'a7@test.flo'), (bob, 'b7@test.flo');
    update public.flo_reglages set code_obligatoire = false, cron_secret = s; -- annulé à la fin
    set local role authenticated;
    perform set_config('request.jwt.claims', json_build_object('sub', alice)::text, true);
    a := public.create_organization('Électricité Agenda', null, null);
    reset role;
    select slug into slug_a from public.organizations where id = a;
    insert into public.memberships (organization_id, user_id, role) values (a, bob, 'member');
    insert into public.services (organization_id, name, duration_minutes) values (a, 'Dépannage', 60) returning id into svc;
    insert into public.availability_rules (organization_id, user_id, weekday, start_time, end_time)
      values (a, alice, 1, '09:00', '12:00'), (a, bob, 1, '09:00', '12:00');

    -- Alice connecte son agenda (elle seule voit son lien)
    set local role authenticated;
    perform set_config('request.jwt.claims', json_build_object('sub', alice)::text, true);
    insert into public.calendar_sources (organization_id, user_id, url) values (a, alice, 'https://calendar.google.com/x.ics') returning id into src;
    perform set_config('request.jwt.claims', json_build_object('sub', bob)::text, true);
    assert (select count(*) from public.calendar_sources) = 0, 'Bob voit le lien d''agenda d''Alice';
    begin insert into public.calendar_sources (organization_id, user_id, url) values (a, alice, 'https://calendar.google.com/y.ics'); assert false, 'Bob a connecté un agenda à la place d''Alice';
    exception when insufficient_privilege then null; end;
    reset role;

    -- Le serveur lit son agenda : occupée lundi 9 h–10 h
    perform set_config('request.jwt.claims', '', true);
    set local role anon;
    begin perform public.busy_replace(repeat('ef', 32), src, '[]'); assert false, 'mauvais secret accepté';
    exception when insufficient_privilege then null; end;
    assert (select count(*) from public.busy_sources(s, slug_a)) = 1, 'agenda à lire non trouvé';
    assert public.busy_replace(s, src, json_build_array(json_build_object('s', (lundi + time '09:00') at time zone 'Europe/Paris', 'e', (lundi + time '10:00') at time zone 'Europe/Paris'))) = 1, 'moment occupé non enregistré';
    assert (select count(*) from public.busy_sources(s, slug_a)) = 0, 'agenda relu alors qu''il vient de l''être';

    -- 9 h reste proposé (Bob est libre) ; la réservation va à Bob, pas à Alice
    assert exists (select 1 from public.public_slots(slug_a, svc, lundi, 1) x where x.slot_time = '09:00'), '9 h devrait rester libre (Bob)';
    r := public.public_book(slug_a, svc, lundi, '09:00', 'Paul', 'Durand', '0611111111', null, null, null);
    reset role;
    assert (select ap.staff_id from public.appointments ap join public.requests q on q.appointment_id = ap.id where q.id = r) = bob, 'rendez-vous donné à Alice alors qu''elle est occupée';
    set local role anon;
    -- Maintenant 9 h n'est plus proposé (Alice occupée, Bob pris), 10 h oui
    assert not exists (select 1 from public.public_slots(slug_a, svc, lundi, 1) x where x.slot_time = '09:00'), '9 h encore proposé';
    assert exists (select 1 from public.public_slots(slug_a, svc, lundi, 1) x where x.slot_time = '10:00'), '10 h devrait être libre';
    reset role;

    -- Dans l'agenda de l'équipe, Bob voit le moment occupé d'Alice (sans titre)
    set local role authenticated;
    perform set_config('request.jwt.claims', json_build_object('sub', bob)::text, true);
    select count(*) into n from public.busy_agenda(lundi, lundi) x where x.user_id = alice and x.start_time = '09:00' and x.end_time = '10:00';
    assert n = 1, 'moment occupé absent de l''agenda';
    reset role;

    -- Lien changé : relu tout de suite
    update public.calendar_sources set url = 'https://calendar.google.com/z.ics' where id = src;
    assert (select last_sync is null and busy_count is null from public.calendar_sources where id = src), 'lien changé sans relecture';

    raise exception using errcode = 'FL000';
  exception when sqlstate 'FL000' then null;
  end;
end
$test$;

select 'OK : agenda existant vérifié (aucune donnée de test conservée)' as resultat;
