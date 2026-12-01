-- Test de l'IA qui lit la boîte mail : à coller dans Supabase > SQL Editor > Run APRÈS la migration 0018.
-- Tout le test s'annule à la fin. Résultat attendu : « OK : boîte mail et rattrapage vérifiés ».
do $test$
declare
  alice constant uuid := '00000000-0000-0000-0000-0000000000a8';
  bob   constant uuid := '00000000-0000-0000-0000-0000000000b8';
  eve   constant uuid := '00000000-0000-0000-0000-0000000000e8';
  a uuid; e uuid; svc uuid; res json; n int;
begin
  delete from auth.users where id in (alice, bob, eve);
  begin
    insert into auth.users (id, email) values (alice, 'a8@test.flo'), (bob, 'b8@test.flo'), (eve, 'e8@test.flo');
    update public.flo_reglages set code_obligatoire = false; -- annulé à la fin
    set local role authenticated;
    perform set_config('request.jwt.claims', json_build_object('sub', alice)::text, true);
    a := public.create_organization('Chauffage Mail', null, null);
    perform set_config('request.jwt.claims', json_build_object('sub', eve)::text, true);
    e := public.create_organization('Autre Entreprise', null, null);
    reset role;
    insert into public.memberships (organization_id, user_id, role) values (a, bob, 'member');
    insert into public.services (organization_id, name, duration_minutes) values (a, 'Dépannage', 60);
    insert into public.services (organization_id, name, duration_minutes, repeat_months) values (a, 'Entretien chaudière', 60, 12) returning id into svc;
    insert into public.customers (organization_id, kind, first_name, last_name, email, phone)
      values (a, 'prospect', 'Paul', 'Durand', 'paul@example.com', null);

    -- Alice connecte sa boîte : Bob ne la voit pas
    set local role authenticated;
    perform set_config('request.jwt.claims', json_build_object('sub', alice)::text, true);
    insert into public.mail_accounts (organization_id, user_id, email, host, secret) values (a, alice, 'alice@gmail.com', 'imap.gmail.com', 'v1.x');
    update public.mail_accounts set inbox_uid = 42, backfill = '{"done": 3}' where user_id = alice;
    update public.mail_accounts set email = 'alice2@gmail.com' where user_id = alice;
    assert (select inbox_uid is null and backfill is null from public.mail_accounts where user_id = alice), 'autre boîte : curseurs non remis à zéro';
    perform set_config('request.jwt.claims', json_build_object('sub', bob)::text, true);
    assert (select count(*) from public.mail_accounts) = 0, 'Bob voit la boîte mail d''Alice';

    -- Ce que l'IA a lu : une demande sans réponse, une facture d'entretien (client connu), une pub, un mail sans contact
    perform set_config('request.jwt.claims', json_build_object('sub', alice)::text, true);
    res := public.mail_import(a, json_build_array(
      json_build_object('message_id', '<m1@x>', 'date', now() - interval '3 days', 'kind', 'demande', 'email', 'Julie.Moreau@Example.com',
                        'phone', '06 12 34 56 78', 'first', 'Julie', 'last', 'Moreau', 'address', '8 rue Sainte-Catherine, Bordeaux',
                        'appareil', 'Chaudière Saunier Duval', 'resume', 'Fuite sous la chaudière, voudrait un passage cette semaine.', 'a_repondre', true),
      json_build_object('message_id', '<m2@x>', 'date', now() - interval '11 months', 'kind', 'intervention', 'email', 'paul@example.com',
                        'appareil', 'Pompe à chaleur Daikin', 'entretien', true, 'done_on', (current_date - interval '11 months' - interval '10 days')::date),
      json_build_object('message_id', '<m3@x>', 'kind', 'autre', 'email', 'promo@fournisseur.fr'),
      json_build_object('message_id', '<m4@x>', 'kind', 'demande', 'email', 'pas-un-email', 'a_repondre', true),
      json_build_object('message_id', '<m5@x>', 'kind', 'intervention', 'email', 'vieux@example.com', 'entretien', true, 'done_on', '2001-01-01')
    ));
    assert (res->>'clients')::int = 2 and (res->>'demandes')::int = 1 and (res->>'entretiens')::int = 1, 'compteurs faux : ' || res::text;
    assert (select kind = 'client' and notes like '%Pompe à chaleur Daikin%' from public.customers where email = 'paul@example.com'), 'fiche existante non complétée';
    assert (select kind = 'prospect' and phone = '06 12 34 56 78' and address like '8 rue%' from public.customers where email = 'julie.moreau@example.com'),
      'nouvelle fiche mal remplie';
    assert (select created_at < now() - interval '2 days' from public.requests where message_id = '<m1@x>'), 'la demande ne garde pas la date de l''e-mail';
    assert (select count(*) from public.past_jobs) = 1, 'intervention trop ancienne gardée';

    -- Même e-mail relu : rien en double
    res := public.mail_import(a, json_build_array(json_build_object('message_id', '<m1@x>', 'kind', 'demande', 'email', 'julie.moreau@example.com', 'a_repondre', true)));
    assert (res->>'demandes')::int = 0 and (select count(*) from public.requests where organization_id = a) = 1, 'demande en double';

    -- L'entretien de Paul (il y a 11 mois, tous les 12 mois) est à prévoir
    assert exists (select 1 from public.due_maintenance() d join public.customers c on c.id = d.customer_id where c.email = 'paul@example.com' and d.service_id = svc),
      'l''entretien retrouvé dans les e-mails n''apparaît pas dans les relances';

    -- Une autre entreprise ne peut rien écrire chez Alice
    perform set_config('request.jwt.claims', json_build_object('sub', eve)::text, true);
    begin
      perform public.mail_import(a, json_build_array(json_build_object('message_id', '<z@x>', 'kind', 'demande', 'email', 'z@example.com', 'a_repondre', true)));
      assert false, 'une autre entreprise a écrit chez Alice';
    exception when insufficient_privilege then null; end;
    assert (select count(*) from public.past_jobs) = 0, 'une autre entreprise voit les interventions d''Alice';
    reset role;

    -- SMS d'entretien : l'intervention retrouvée compte aussi (SMS 30 jours avant l'échéance)
    update public.organizations set sms_reminders = true, booking_enabled = true where id = a;
    update public.customers set phone = '06 11 22 33 44' where email = 'paul@example.com';
    update public.flo_reglages set cron_secret = repeat('ab', 32);
    assert exists (select 1 from public.maintenance_sms_due(repeat('ab', 32)) m where m.service_id = svc), 'pas de SMS pour l''entretien retrouvé';

    raise exception 'fin_du_test';
  exception when others then
    if sqlerrm <> 'fin_du_test' then raise; end if;
  end;
  raise notice 'OK : boîte mail et rattrapage vérifiés';
end
$test$;
