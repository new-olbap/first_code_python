-- Test de la démo en lecture seule : à coller dans Supabase > SQL Editor > Run APRÈS la migration 0013.
-- Tout le test s'annule à la fin. Résultat attendu : « OK : démo en lecture seule vérifiée ».
do $test$
declare
  thomas constant uuid := '00000000-0000-0000-0000-0000000000d1';
  autre  constant uuid := '00000000-0000-0000-0000-0000000000d2';
  visite constant uuid := '00000000-0000-0000-0000-00000000aaa1';
  script constant uuid := '00000000-0000-0000-0000-00000000bbb1';
  a uuid; n int;
begin
  delete from auth.users where id in (thomas, autre);
  begin
    insert into auth.users (id, email) values (thomas, 'd1@test.flo'), (autre, 'd2@test.flo');
    update public.flo_reglages set code_obligatoire = false, demo_user = thomas; -- annulé à la fin
    set local role authenticated;
    perform set_config('request.jwt.claims', json_build_object('sub', thomas, 'session_id', script)::text, true);
    a := public.create_organization('Plomberie Démo', null, null);

    -- Un autre compte ne peut pas se faire passer pour la démo
    perform set_config('request.jwt.claims', json_build_object('sub', autre, 'session_id', visite)::text, true);
    begin perform public.demo_mark_session(); assert false, 'un autre compte a marqué sa session';
    exception when insufficient_privilege then null; end;

    -- Session de visite : elle lit, mais n'écrit rien
    perform set_config('request.jwt.claims', json_build_object('sub', thomas, 'session_id', visite)::text, true);
    perform public.demo_mark_session();
    assert public.is_demo_visit(), 'session de visite non reconnue';
    assert (select count(*) from public.organizations where id = a) = 1, 'la visite ne voit pas l''entreprise';
    begin insert into public.customers (organization_id, last_name) values (a, 'Intrus'); assert false, 'ajout accepté pendant la visite';
    exception when insufficient_privilege then null; end;
    update public.organizations set name = 'Piraté' where id = a;
    get diagnostics n = row_count; assert n = 0, 'modification acceptée pendant la visite';
    delete from public.memberships where organization_id = a;
    get diagnostics n = row_count; assert n = 0, 'suppression acceptée pendant la visite';
    begin perform public.delete_my_account(); assert false, 'compte supprimable pendant la visite';
    exception when insufficient_privilege then null; end;
    begin perform public.my_calendar_token(true); assert false, 'lien d''agenda changé pendant la visite';
    exception when insufficient_privilege then null; end;
    perform public.my_calendar_token(); -- lire son lien reste possible

    -- Une autre session du même compte (vos démos, scripts/demo.mjs) écrit normalement
    perform set_config('request.jwt.claims', json_build_object('sub', thomas, 'session_id', script)::text, true);
    assert not public.is_demo_visit(), 'session normale prise pour une visite';
    insert into public.customers (organization_id, last_name) values (a, 'Client normal');
    update public.organizations set name = 'Plomberie Démo 2' where id = a;
    get diagnostics n = row_count; assert n = 1, 'session normale bloquée';
    reset role;
    assert (select count(*) from public.customers where organization_id = a) = 1, 'il devrait y avoir un seul client';

    raise exception using errcode = 'FL000';
  exception when sqlstate 'FL000' then null;
  end;
end
$test$;

select 'OK : démo en lecture seule vérifiée (aucune donnée de test conservée)' as resultat;
