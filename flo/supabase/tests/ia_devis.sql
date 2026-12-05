-- Test des devis sans réponse : à coller dans Supabase > SQL Editor > Run APRÈS la migration 0019.
-- Tout le test s'annule à la fin. Résultat attendu : « OK : devis sans réponse vérifiés ».
do $test$
declare
  alice constant uuid := '00000000-0000-0000-0000-0000000000a9';
  eve   constant uuid := '00000000-0000-0000-0000-0000000000e9';
  a uuid; res json;
begin
  delete from auth.users where id in (alice, eve);
  begin
    insert into auth.users (id, email) values (alice, 'a9@test.flo'), (eve, 'e9@test.flo');
    update public.flo_reglages set code_obligatoire = false; -- annulé à la fin
    set local role authenticated;
    perform set_config('request.jwt.claims', json_build_object('sub', eve)::text, true);
    perform public.create_organization('Autre Devis', null, null);
    perform set_config('request.jwt.claims', json_build_object('sub', alice)::text, true);
    a := public.create_organization('Plomberie Devis', null, null);

    -- L'IA a trouvé 4 devis envoyés : sans réponse (10 j), déjà répondu, trop récent (3 j), et un 2e mail du même devis
    res := public.mail_import(a, json_build_array(
      json_build_object('message_id', '<d1@x>', 'date', now() - interval '10 days', 'kind', 'devis', 'email', 'Marc@Example.com',
                        'first', 'Marc', 'last', 'Leroy', 'objet', 'Remplacement chauffe-eau 200 L', 'amount_cents', 145000),
      json_build_object('message_id', '<d2@x>', 'date', now() - interval '20 days', 'kind', 'devis', 'email', 'paul@example.com',
                        'last', 'Durand', 'objet', 'Salle de bain', 'answered', true),
      json_build_object('message_id', '<d3@x>', 'date', now() - interval '3 days', 'kind', 'devis', 'email', 'julie@example.com', 'objet', 'Robinet'),
      json_build_object('message_id', '<d1@x>', 'date', now() - interval '10 days', 'kind', 'devis', 'email', 'marc@example.com')
    ));
    assert (res->>'devis')::int = 2 and (res->>'clients')::int = 3, 'compteurs faux : ' || res::text;
    assert (select count(*) from public.quotes_sent) = 3, 'devis en double';
    assert (select count(*) from public.quotes_due()) = 1, 'devis à relancer faux';
    assert (select subject = 'Remplacement chauffe-eau 200 L' and amount_cents = 145000 from public.quotes_due()), 'devis mal enregistré';

    -- Un rendez-vous pris depuis : plus à relancer ; annulé : de nouveau à relancer
    insert into public.appointments (organization_id, customer_id, staff_id, starts_at, ends_at)
      select a, c.id, alice, now() + interval '2 days', now() + interval '2 days 1 hour' from public.customers c where c.email = 'marc@example.com';
    assert (select count(*) from public.quotes_due()) = 0, 'devis à relancer malgré un rendez-vous';
    update public.appointments set status = 'cancelled' where organization_id = a;
    assert (select count(*) from public.quotes_due()) = 1, 'rendez-vous annulé : devis non relancé';
    -- Le client répond par e-mail : réglé
    res := public.mail_import(a, json_build_array(json_build_object('message_id', '<c1@x>', 'date', now(), 'kind', 'contact', 'email', 'marc@example.com')));
    assert (select count(*) from public.quotes_due()) = 0, 'devis répondu encore à relancer';
    assert (select answered_at is not null from public.quotes_sent where message_id = '<d1@x>'), 'réponse du client non notée';

    -- Réglé à la main par l'artisan
    update public.quotes_sent set answered_at = null where message_id = '<d1@x>';
    update public.quotes_sent set closed_at = now() where message_id = '<d1@x>';
    assert (select count(*) from public.quotes_due()) = 0, 'devis réglé encore à relancer';

    -- Une autre entreprise ne voit rien et ne peut rien écrire
    perform set_config('request.jwt.claims', json_build_object('sub', eve)::text, true);
    assert (select count(*) from public.quotes_sent) = 0, 'une autre entreprise voit les devis';
    begin
      perform public.mail_import(a, json_build_array(json_build_object('message_id', '<z@x>', 'kind', 'devis', 'email', 'z@example.com')));
      assert false, 'une autre entreprise a écrit un devis';
    exception when insufficient_privilege then null; end;
    reset role;

    raise exception 'fin_du_test';
  exception when others then
    if sqlerrm <> 'fin_du_test' then raise; end if;
  end;
  raise notice 'OK : devis sans réponse vérifiés';
end
$test$;
