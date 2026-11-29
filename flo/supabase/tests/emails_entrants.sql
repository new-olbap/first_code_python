-- Test des e-mails reçus automatiquement : à coller dans Supabase > SQL Editor > Run APRÈS la migration 0012.
-- Tout le test s'annule à la fin. Résultat attendu : « OK : e-mails entrants vérifiés ».
do $test$
declare
  alice constant uuid := '00000000-0000-0000-0000-0000000000e1';
  bob   constant uuid := '00000000-0000-0000-0000-0000000000e2';
  s constant text := repeat('ab', 32);
  a uuid; b uuid; al text; bl text; res text; n int; cli uuid;
begin
  delete from auth.users where id in (alice, bob);
  begin
    insert into auth.users (id, email) values (alice, 'e1@test.flo'), (bob, 'e2@test.flo');
    update public.flo_reglages set code_obligatoire = false, inbound_secret = s; -- annulé à la fin
    set local role authenticated;
    perform set_config('request.jwt.claims', json_build_object('sub', alice)::text, true);
    a := public.create_organization('Plomberie Martin', null, null);
    perform set_config('request.jwt.claims', json_build_object('sub', bob)::text, true);
    b := public.create_organization('SARL Martin et Fils', null, null);
    reset role;
    select email_alias into al from public.organizations where id = a;
    select email_alias into bl from public.organizations where id = b;
    assert al = 'martin', 'adresse courte attendue « martin », obtenu ' || coalesce(al, 'rien');
    assert bl = 'martin-fils', 'adresse attendue « martin-fils », obtenu ' || coalesce(bl, 'rien');

    -- Adresse réservée ou déjà prise : refusée
    begin update public.organizations set email_alias = 'contact' where id = a; assert false, 'adresse réservée acceptée';
    exception when check_violation then null; end;
    begin update public.organizations set email_alias = 'martin-fils' where id = a; assert false, 'adresse en double acceptée';
    exception when unique_violation then null; end;

    perform set_config('request.jwt.claims', '', true);
    set local role anon;
    -- Mauvais secret : refusé
    begin perform public.inbound_email(repeat('cd', 32), 'martin@getflo.eu', null, 'x@y.fr', null, 'X', null, null, null, null, 'hi');
      assert false, 'mauvais secret accepté';
    exception when insufficient_privilege then null; end;
    -- La fonction interne n'est pas appelable directement
    begin perform public.inbound_org(s, 'martin@getflo.eu'); assert false, 'inbound_org appelable par anon';
    exception when insufficient_privilege then null; end;

    -- Adresse inconnue
    assert public.inbound_email(s, 'personne@getflo.eu', null, 'x@y.fr', null, 'X', null, null, null, null, 'hi') = 'inconnu', 'adresse inconnue';
    -- E-mail d'un client : fiche créée + demande (majuscules et +étiquette acceptées)
    res := public.inbound_email(s, 'Martin+devis@getflo.eu', '<m1@mail>', 'Paul.Durand@exemple.fr', 'Paul', 'Durand', null, null, null, '06 12 34 56 78', E'Objet : Devis salle de bain\n\nBonjour…');
    assert res = 'ok', 'premier e-mail : ' || res;
    -- Le même e-mail reçu deux fois : une seule demande
    assert public.inbound_email(s, 'martin@getflo.eu', '<m1@mail>', 'paul.durand@exemple.fr', 'Paul', 'Durand', null, null, null, null, 'bis') = 'doublon', 'doublon non détecté';
    -- Transféré à la main par l'artisan : le client est celui cité dans le texte ; il est déjà connu
    assert public.inbound_email(s, 'martin@getflo.eu', '<m2@mail>', 'E1@test.flo', 'Alice', null, 'paul.durand@exemple.fr', 'Paul', 'Durand', null, 'Tr : fuite') = 'ok', 'transfert à la main';
    -- Notice Gmail : code et lien gardés ; lien d'un autre site ignoré
    assert public.inbound_notice(s, 'martin@getflo.eu', '#123456789', 'https://mail-settings.google.com/mail/vf-abc') = 'ok', 'notice';
    reset role;

    select count(*) into n from public.customers where organization_id = a;
    assert n = 1, 'fiche client en double : ' || n;
    select id into cli from public.customers where organization_id = a;
    assert (select email = 'paul.durand@exemple.fr' and first_name = 'Paul' and last_name = 'Durand' and phone = '06 12 34 56 78' and kind = 'prospect'
              from public.customers where id = cli), 'fiche client mal remplie';
    assert (select count(*) from public.requests where organization_id = a and customer_id = cli and source = 'email' and status = 'new') = 2, 'deux demandes attendues';
    assert (select count(*) from public.requests where organization_id = b) = 0, 'demande arrivée chez la mauvaise entreprise';
    assert (select inbound_notice->>'code' = '123456789' and inbound_notice->>'link' like 'https://mail-settings.google.com/%' from public.organizations where id = a), 'notice mal gardée';

    set local role anon;
    perform public.inbound_notice(s, 'martin@getflo.eu', '1', 'https://piege.example/vol');
    reset role;
    assert (select inbound_notice->>'link' is null from public.organizations where id = a), 'lien non Google accepté';

    -- L'équipe de l'entreprise B ne voit pas la notice de A (RLS)
    set local role authenticated;
    perform set_config('request.jwt.claims', json_build_object('sub', bob)::text, true);
    assert (select count(*) from public.organizations where id = a) = 0, 'B voit l''entreprise A';
    reset role;

    raise exception using errcode = 'FL000';
  exception when sqlstate 'FL000' then null;
  end;
end
$test$;

select 'OK : e-mails entrants vérifiés (aucune donnée de test conservée)' as resultat;
