-- Test des rappels SMS et du point du matin : à coller dans Supabase > SQL Editor > Run APRÈS la migration 0014.
-- Tout le test s'annule à la fin. Résultat attendu : « OK : rappels et point du matin vérifiés ».
do $test$
declare
  alice constant uuid := '00000000-0000-0000-0000-0000000000f1';
  s constant text := repeat('cd', 32);
  tz constant text := 'Europe/Paris';
  demain timestamptz := (((now() at time zone tz)::date + 1) + time '10:00') at time zone tz;
  aujourdhui timestamptz := (((now() at time zone tz)::date) + time '23:00') at time zone tz;
  a uuid; mobile uuid; fixe uuid; r1 uuid; r2 uuid; r3 uuid; n int; d record;
begin
  delete from auth.users where id = alice;
  begin
    insert into auth.users (id, email) values (alice, 'f1@test.flo');
    update public.flo_reglages set code_obligatoire = false, cron_secret = s, demo_user = null; -- annulé à la fin
    set local role authenticated;
    perform set_config('request.jwt.claims', json_build_object('sub', alice)::text, true);
    a := public.create_organization('Plomberie Rappel', null, null);
    reset role;
    update public.organizations set phone = '05 56 00 00 00' where id = a;
    insert into public.customers (organization_id, last_name, phone) values (a, 'Mobile', '06 12 34 56 78') returning id into mobile;
    insert into public.customers (organization_id, last_name, phone) values (a, 'Fixe', null) returning id into fixe;
    insert into public.appointments (organization_id, customer_id, staff_id, starts_at, ends_at, status)
      values (a, mobile, alice, demain, demain + interval '1 hour', 'confirmed') returning id into r1;
    insert into public.appointments (organization_id, customer_id, staff_id, starts_at, ends_at, status)
      values (a, fixe, alice, demain + interval '2 hours', demain + interval '3 hours', 'confirmed') returning id into r2;   -- sans téléphone : pas de rappel
    insert into public.appointments (organization_id, customer_id, staff_id, starts_at, ends_at, status)
      values (a, mobile, alice, demain + interval '4 hours', demain + interval '5 hours', 'pending') returning id into r3;   -- pas confirmé : pas de rappel
    insert into public.appointments (organization_id, customer_id, staff_id, starts_at, ends_at, status)
      values (a, mobile, alice, aujourdhui, aujourdhui + interval '30 minutes', 'confirmed');                               -- aujourd'hui : point du matin

    set local role anon;
    begin perform * from public.reminders_due(repeat('ef', 32)); assert false, 'mauvais secret accepté';
    exception when insufficient_privilege then null; end;
    select count(*) into n from public.reminders_due(s) x where x.org_name = 'Plomberie Rappel';
    assert n = 1, 'un seul rappel attendu, obtenu ' || n;
    select * into d from public.reminders_due(s) x where x.org_name = 'Plomberie Rappel';
    assert d.id = r1 and d.start_time = '10:00' and d.org_phone = '05 56 00 00 00' and d.phone = '06 12 34 56 78', 'rappel mal rempli';
    assert public.reminders_sent(s, array[r1]) = 1, 'rappel non marqué';
    assert not exists (select 1 from public.reminders_due(s) x where x.id = r1), 'rappel envoyé deux fois';
    reset role;

    -- Rendez-vous déplacé au lendemain à 11 h : un nouveau rappel partira
    update public.appointments set starts_at = starts_at + interval '1 hour', ends_at = ends_at + interval '1 hour' where id = r1;
    assert (select reminder_sent_at is null from public.appointments where id = r1), 'rappel non remis à zéro après déplacement';
    -- Rappels coupés par l'entreprise
    update public.organizations set sms_reminders = false where id = a;
    set local role anon;
    assert not exists (select 1 from public.reminders_due(s) x where x.id = r1), 'rappel envoyé alors que coupé';

    -- Point du matin : le rendez-vous du jour, et rien pour qui l'a désactivé
    select * into d from public.morning_digest(s) x where x.email = 'f1@test.flo';
    assert d.email is not null and json_array_length(d.rdv) = 1 and d.org_name = 'Plomberie Rappel', 'point du matin incomplet';
    reset role;
    update public.profiles set morning_digest = false where id = alice;
    set local role anon;
    assert not exists (select 1 from public.morning_digest(s) x where x.email = 'f1@test.flo'), 'point du matin envoyé alors que désactivé';
    reset role;

    raise exception using errcode = 'FL000';
  exception when sqlstate 'FL000' then null;
  end;
end
$test$;

select 'OK : rappels et point du matin vérifiés (aucune donnée de test conservée)' as resultat;
