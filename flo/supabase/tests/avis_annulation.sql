-- Test des avis Google, de l'annulation par le client et de l'entretien annuel : à coller dans Supabase > SQL Editor > Run APRÈS la migration 0015.
-- Tout le test s'annule à la fin. Résultat attendu : « OK : avis, annulation et entretien vérifiés ».
do $test$
declare
  alice constant uuid := '00000000-0000-0000-0000-0000000000f2';
  s constant text := repeat('cd', 32);
  a uuid; cli uuid; svc uuid; loin uuid; proche uuid; fini uuid; tok text; tok2 text; j json; n int;
begin
  delete from auth.users where id = alice;
  begin
    insert into auth.users (id, email) values (alice, 'f2@test.flo');
    update public.flo_reglages set code_obligatoire = false, cron_secret = s, demo_user = null; -- annulé à la fin
    set local role authenticated;
    perform set_config('request.jwt.claims', json_build_object('sub', alice)::text, true);
    a := public.create_organization('Chauffage Avis', null, null);
    reset role;
    update public.organizations set google_review_url = 'https://g.page/r/test/review', phone = '05 56 11 22 33' where id = a;
    insert into public.customers (organization_id, first_name, last_name, phone) values (a, 'Léa', 'Client', '06 11 22 33 44') returning id into cli;
    insert into public.services (organization_id, name, duration_minutes, repeat_months) values (a, 'Entretien chaudière', 60, 12) returning id into svc;
    insert into public.appointments (organization_id, customer_id, service_id, staff_id, starts_at, ends_at, status)
      values (a, cli, svc, alice, now() + interval '3 days', now() + interval '3 days 1 hour', 'confirmed') returning id, client_token into loin, tok;
    insert into public.appointments (organization_id, customer_id, staff_id, starts_at, ends_at, status)
      values (a, cli, alice, now() + interval '1 hour', now() + interval '2 hours', 'confirmed') returning id, client_token into proche, tok2;
    insert into public.appointments (organization_id, customer_id, service_id, staff_id, starts_at, ends_at, status)
      values (a, cli, svc, alice, now() - interval '3 hours', now() - interval '2 hours', 'confirmed') returning id into fini;
    assert tok ~ '^[0-9a-f]{12}$', 'jeton client absent';

    -- Le client voit son rendez-vous, sans rien de plus
    set local role anon;
    j := public.client_appointment(tok);
    assert j->>'org' = 'Chauffage Avis' and j->>'service' = 'Entretien chaudière' and (j->>'can_change')::boolean, 'page client incomplète';
    assert j->>'notes' is null and j->>'staff' is null, 'la page client montre trop d''informations';
    assert public.client_appointment('000000000000') is null and public.client_appointment('x') is null, 'jeton inventé accepté';
    -- Moins de 2 h avant : plus modifiable en ligne
    assert not (public.client_appointment(tok2)->>'can_change')::boolean and not public.client_cancel(tok2), 'annulation tardive acceptée';
    -- Annulation par le client
    assert public.client_cancel(tok), 'annulation refusée';
    assert not public.client_cancel(tok), 'annulé deux fois';
    reset role;
    assert (select status = 'cancelled' and cancelled_by_client_at is not null from public.appointments where id = loin), 'annulation mal enregistrée';

    -- Avis Google : l'intervention terminée il y a 2 h, une seule fois
    set local role anon;
    select count(*) into n from public.reviews_due(s) x where x.customer_id = cli and x.review_url = 'https://g.page/r/test/review';
    assert n = 1, 'demande d''avis attendue';
    assert public.reviews_sent(s, array[cli]) = 1, 'avis non marqué';
    assert not exists (select 1 from public.reviews_due(s) x where x.customer_id = cli), 'avis demandé deux fois';

    -- Point du matin : l'annulation par le client apparaît
    assert exists (select 1 from public.morning_digest(s) x where x.email = 'f2@test.flo' and json_array_length(x.cancelled) = 1), 'annulation absente du point du matin';
    reset role;

    -- Entretien : dernier passage il y a 11 mois et demi, rien de prévu → SMS, une fois
    update public.appointments set starts_at = now() - interval '350 days', ends_at = now() - interval '350 days' + interval '1 hour' where id = fini;
    set local role anon;
    select count(*) into n from public.maintenance_sms_due(s) x where x.customer_id = cli and x.service = 'Entretien chaudière';
    assert n = 1, 'relance d''entretien attendue';
    perform public.maintenance_sms_sent(s, (select json_agg(json_build_object('customer_id', x.customer_id, 'service_id', x.service_id, 'due_on', x.due_on)) from public.maintenance_sms_due(s) x where x.customer_id = cli));
    assert not exists (select 1 from public.maintenance_sms_due(s) x where x.customer_id = cli), 'entretien relancé deux fois';
    begin perform * from public.maintenance_sms_due(repeat('ef', 32)); assert false, 'mauvais secret accepté';
    exception when insufficient_privilege then null; end;
    reset role;

    raise exception using errcode = 'FL000';
  exception when sqlstate 'FL000' then null;
  end;
end
$test$;

select 'OK : avis, annulation et entretien vérifiés (aucune donnée de test conservée)' as resultat;
