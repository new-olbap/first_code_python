# FLO — prototype du dashboard

Étape 02 du plan : dashboard interactif avec données fictives (style **Coral Glass**).

```bash
cd flo
npm install
npm run dev   # http://localhost:3000
```

- Couleurs : tokens dans `src/app/globals.css` (`:root`) — changer `--accent`, `--accent-2`, `--bg` pour tester une autre direction.
- Données de démo du dashboard : `src/lib/demo.ts` (remplacées à l’étape 04).
- Menu / pages : `src/lib/nav.ts`. Les pages autres que le dashboard affichent pour l’instant leurs actions prévues.

Stack : Next.js 15 (App Router) · Tailwind CSS 4 · Motion · Lucide · Recharts.

## Comptes et entreprises (étape 03)

1. Supabase > **SQL Editor** : coller et exécuter `supabase/migrations/0001_comptes.sql`.
2. Puis exécuter `supabase/tests/isolation.sql` : doit afficher `OK : isolation vérifiée` (tout est annulé ensuite).
3. Supabase > **Authentication > URL Configuration** : Site URL `http://localhost:3000`, Redirect URLs `http://localhost:3000/**`.
4. Créer `flo/.env.local` :
   ```
   NEXT_PUBLIC_SUPABASE_URL=https://<projet>.supabase.co
   NEXT_PUBLIC_SUPABASE_ANON_KEY=<clé anon / publishable>
   ```

Rôles : `owner` (tout, dont l’abonnement), `admin` (entreprise + équipe sauf propriétaires), `member` (lecture de l’entreprise).
Les règles d’accès sont dans la base (RLS), pas seulement dans l’interface.

Test d’isolation sur le vrai projet (crée 2 comptes test-flo-…@mailinator.com, « Confirm email » doit être désactivé) :
```bash
node --env-file=.env.local scripts/check-isolation.mjs
```

Test d’isolation sur un PostgreSQL local (sans Supabase) :
```bash
psql -d <base_vide> -v ON_ERROR_STOP=1 -f supabase/tests/local_stub.sql \
  -f supabase/migrations/0001_comptes.sql -f supabase/tests/isolation.sql
```

## Synchronisation avec l’agenda du téléphone (migration 0009)

1. Supabase > **SQL Editor** : coller et exécuter `supabase/migrations/0009_calendrier.sql`.
2. Vérifier avec `supabase/tests/calendrier.sql` (tout est annulé ensuite) : doit afficher `OK : synchronisation d'agenda vérifiée`.
3. Dans FLO : **Paramètres > Mes rendez-vous dans l’agenda de mon téléphone** → « Ajouter à Google Agenda » ou « Ajouter à l’iPhone ».

Chaque personne a un lien secret `/cal/<jeton>.ics` (lecture seule, sans les rendez-vous annulés, 60 jours passés et 1 an à venir).
Google relit le lien toutes les quelques heures, Apple environ toutes les heures. Test du format : `node scripts/test-ics.mjs`.

## Page de présentation (site public)

- Un visiteur non connecté qui ouvre l’adresse principale (`/`) voit la page de présentation (`src/app/decouvrir`) ; un artisan connecté arrive sur son tableau de bord.
- Référencement : `robots.txt` et `sitemap.xml` sont générés (`src/app/robots.ts`, `src/app/sitemap.ts`), avec des données structurées « logiciel » dans la page.
- Quand Flo aura son nom de domaine, ajouter sur Vercel la variable `NEXT_PUBLIC_SITE_URL` (ex. `https://getflo.app`), puis redéployer.
- Style : noir et blanc sur fond papier, filets fins, étiquettes en Geist Mono, une seule couleur (le vert des coches). Logo noir (`src/components/FloLogo.tsx`, couleur du texte par défaut).
- Images : `public/decouvrir/` (vraies captures de Flo avec les données de démonstration).

## Inscription fermée : codes d'accès (migration 0010)

1. Supabase > **SQL Editor** : exécuter `supabase/migrations/0010_codes_acces.sql`, puis le test `supabase/tests/codes_acces.sql` (« OK : codes d'accès vérifiés »).
2. Pour chaque client qui a payé : `select public.nouveau_code('Nom du client');` dans le SQL Editor. Le code (ex. `FLO-7K2M-Q9XD`) sert une seule fois, à la création de l'entreprise (page « Bienvenue »).
3. Suivi : `select * from public.codes_acces order by created_at desc;`
4. Les salariés invités depuis la page Équipe n'ont pas besoin de code.

Les tests SQL des autres étapes coupent l'obligation du code le temps du test (tout est annulé à la fin) : ils demandent donc la migration 0010.

## Adresse tapée par un client déjà connu (migration 0011)

Supabase > **SQL Editor** : exécuter `supabase/migrations/0011_adresse_reservation.sql`, puis le test `supabase/tests/demandes_email.sql` (« OK : demandes par e-mail vérifiées »).
Quand un client déjà dans FLO réserve avec une autre adresse, sa fiche ne change pas, mais l'adresse tapée apparaît en tête de la note du rendez-vous.

Réglage Supabase à faire une fois : **Project Settings > Data API > Max rows = 50000** (par défaut 1000, ce qui coupait l'export, la détection des doublons et les statistiques sur 12 mois).

## Demandes reçues automatiquement par e-mail (migration 0012)

Chaque entreprise a une adresse de réception courte, créée toute seule (« Plomberie Martin » → `martin@<domaine>`).
L'artisan garde son adresse : un filtre de sa messagerie envoie une copie des demandes de devis à cette adresse, et elles arrivent dans **Demandes**.
Chemin d'un e-mail : messagerie de l'artisan → Cloudflare (Email Routing) → Worker `cloudflare/email-worker.js` → `/api/inbound` → `inbound_email()` dans Supabase.

1. Supabase > **SQL Editor** : exécuter `supabase/migrations/0012_emails_entrants.sql`, puis le test `supabase/tests/emails_entrants.sql` (« OK : e-mails entrants vérifiés »).
   Lire le secret : `select inbound_secret from public.flo_reglages;` (à ne donner qu'à Cloudflare).
2. **Cloudflare** (gratuit) : ajouter le domaine, puis mettre chez le vendeur du domaine les 2 serveurs DNS donnés par Cloudflare.
   - Email > **Email Routing** : activer. Adresses personnalisées (`contact@`, `alexandre@`…) → votre Gmail.
   - Workers : créer un worker `flo-email`, coller `cloudflare/email-worker.js`, variables `FLO_URL` = `https://<domaine>/api/inbound` et `FLO_SECRET` (type Secret) = le secret.
   - Email Routing > **Adresse fourre-tout (catch-all)** : Envoyer au worker `flo-email`.
3. **Vercel** : variable `FLO_EMAIL_DOMAIN` = le domaine (ex. `getflo.eu`), puis Redeploy. La section « Recevoir les demandes par e-mail » apparaît alors dans Paramètres.
4. Test : depuis une Gmail, écrire à `<adresse de l'entreprise>@<domaine>` un mail contenant « devis » → il apparaît dans Demandes.

Noms réservés (jamais donnés à une entreprise) : voir `email_alias_reserved()` dans la migration. Le même e-mail reçu deux fois ne crée qu'une demande ; 200 e-mails par jour et par entreprise au maximum.

## Démo publique en lecture seule (migration 0013)

Le bouton « Voir la démo » du site ouvre `/demo`, qui connecte le visiteur au compte de démonstration (Plomberie Martin) sans lui montrer le mot de passe.
La session du visiteur est marquée « visite » : la base refuse alors tout ajout, modification ou suppression. Vos propres connexions au compte et `scripts/demo.mjs` gardent tous les droits.

1. Supabase > **SQL Editor** : exécuter `supabase/migrations/0013_demo_lecture_seule.sql`, puis le test `supabase/tests/demo.sql` (« OK : démo en lecture seule vérifiée »).
2. **Vercel** : variables `DEMO_EMAIL` et `DEMO_PASSWORD` (celles de `.env.local`), puis Redeploy.

shortcut: un visiteur très technique peut encore changer le mot de passe du compte de démo par l'API d'authentification de Supabase (hors de la base). Si `/demo` affiche « La démo n'est pas disponible », remettre le mot de passe dans Supabase > Authentication > Users.

## Rendez-vous : SMS au client, rappel la veille, point du matin (migration 0014)

- **WhatsApp** : bouton « Répondre sur WhatsApp » à côté de l'e-mail et du SMS (Demandes, Relances), et sur la fiche d'un rendez-vous. Le message part du téléphone de l'artisan.
- **Réservation acceptée ou refusée** (Demandes ou Agenda) : le client reçoit un SMS, avec un lien pour choisir un autre créneau en cas de refus.
- **Rappel la veille** : tous les jours vers 17 h, SMS aux clients qui ont un rendez-vous confirmé le lendemain. Réglable par entreprise dans Paramètres.
- **Point du matin** : tous les jours vers 6 h, e-mail à chaque membre avec ses rendez-vous du jour et les demandes à traiter. Désactivable dans Paramètres > Mon profil.

SMS seulement vers les mobiles (06, 07, numéros étrangers), jamais vers les numéros de fiction de la démo. Sans les variables ci-dessous, rien ne part.

1. Supabase > **SQL Editor** : exécuter `supabase/migrations/0014_rappels.sql`, puis le test `supabase/tests/rappels_sms.sql`. Lire le secret : `select cron_secret from public.flo_reglages;`
2. **Brevo** (brevo.com) : créer le compte, enregistrer l'expéditeur SMS « FLO » pour la France, acheter des crédits SMS ; pour les e-mails, ajouter le domaine (getflo.eu) et ses enregistrements DNS dans Cloudflare. Créer une clé d'API.
3. **Vercel** : `BREVO_API_KEY` (la clé), `MAIL_FROM` (ex. `bonjour@getflo.eu`), `CRON_SECRET` (le secret lu à l'étape 1), facultatif `SMS_SENDER` (par défaut `FLO`), puis Redeploy. Les horaires sont dans `vercel.json` (16 h et 5 h en heure UTC).

## Avis Google, annulation par le client, entretien annuel, matin ou après-midi, tournée (migration 0015)

- **Le client annule ou déplace lui-même** : les SMS de confirmation et de rappel contiennent un lien court `/rdv/<jeton>`. Le client y annule (jusqu'à 2 h avant), ou annule puis choisit un autre créneau. L'artisan le voit dans l'agenda et dans son point du matin.
- **Avis Google** : le soir de l'intervention (tâche de 17 h), SMS au client avec le lien d'avis de l'entreprise (Paramètres), une seule fois par client.
- **Entretien annuel** : SMS 30 jours avant l'échéance (prestations avec « à refaire tous les … mois »), avec le lien de réservation, une fois par échéance.
- **Matin ou après-midi** : sur la page de réservation, le client choisit le moment, puis l'heure.
- **Itinéraire du jour** (vue Jour de l'agenda) : mes rendez-vous avec une adresse, dans l'ordre, ouverts dans Google Maps.

Supabase > **SQL Editor** : exécuter `supabase/migrations/0015_avis_annulation_entretien.sql`, puis le test `supabase/tests/avis_annulation.sql`. Les SMS partent avec la configuration Brevo de la migration 0014.

## Agenda existant connecté : Google, iPhone, Outlook (migration 0017)

Dans Paramètres > **Mon agenda existant**, chaque membre colle le lien iCal secret de son agenda (Google : « Adresse secrète au format iCal » ; iPhone : lien du calendrier public ; Outlook : lien ICS publié). Flo en lit seulement les heures occupées, au plus toutes les 10 minutes (à l'affichage de la page de réservation ou de l'agenda) :

- la page de réservation ne propose plus ces créneaux, et une réservation ne tombe jamais sur un membre déjà pris ;
- l'agenda de Flo montre ces moments en gris pointillé « Occupé · Prénom ».

Seuls les liens de Google Agenda, d'iCloud et d'Outlook sont acceptés. Les événements « disponible », annulés, ou venant de Flo lui-même sont ignorés.

1. Supabase > **SQL Editor** : exécuter `supabase/migrations/0017_agenda_externe.sql`, puis le test `supabase/tests/agenda_externe.sql`.
2. **Vercel** : la variable `CRON_SECRET` (voir migration 0014) doit être présente, sinon les agendas connectés ne sont jamais lus.

## L'IA lit la boîte mail : demandes, clients, entretiens (migration 0018)

Dans Paramètres > **L'IA lit ma boîte mail**, chaque membre connecte sa boîte (adresse + mot de passe d'application ; Gmail, Orange, SFR, Free, Outlook, OVH…). Flo la lit en lecture seule :

- **Rattrapage** (page `/parametres/boite-mail`, à lancer une fois) : les e-mails reçus et envoyés des 18 derniers mois (3 000 au plus), par étapes de 25 secondes. L'IA en sort les fiches clients (avec l'appareil), les demandes récentes encore sans réponse (→ Demandes), et les entretiens passés retrouvés dans les factures et attestations (→ « Entretiens à prévoir » dans À relancer, et le SMS 30 jours avant l'échéance).
- **Tri continu** : à l'ouverture de l'Accueil ou des Demandes (au plus toutes les 10 minutes), les nouveaux e-mails sont lus après l'affichage de la page. Plus besoin du transfert Gmail ni du domaine pour recevoir les demandes.

Flo ne garde pas les e-mails, seulement ce qui en sort. Le mot de passe est chiffré (AES-256-GCM) avec une clé qui n'est que dans Vercel. Seuls les serveurs de messagerie de la liste sont contactés.

1. Supabase > **SQL Editor** : exécuter `supabase/migrations/0018_ia_boite_mail.sql`, puis le test `supabase/tests/ia_boite_mail.sql`. Créer la clé de chiffrement : `select encode(extensions.gen_random_bytes(32), 'base64');`
2. **Vercel** : `MAIL_SECRET_KEY` (la clé de l'étape 1 : la changer rend les mots de passe enregistrés illisibles), `IA_API_KEY` (la clé du fournisseur d'IA), puis Redeploy. Facultatif : `IA_API_URL` (par défaut `https://api.deepseek.com` ; Mistral : `https://api.mistral.ai/v1`) et `IA_MODEL` (par défaut `deepseek-flash` ; Mistral : par ex. `mistral-small-latest`).

Sans ces deux variables, la section n'apparaît pas. Le fournisseur d'IA est affiché à l'artisan avant qu'il connecte sa boîte : les e-mails contiennent les données de ses clients (RGPD), préférer un fournisseur hébergé en Europe pour de vrais clients.

## Devis sans réponse, résultat du rattrapage nom par nom (migration 0019)

- **Devis sans réponse** : l'IA repère dans les e-mails envoyés les devis de l'artisan (objet, montant). Si le client n'a pas répondu depuis (aucun e-mail reçu de lui) et qu'aucun rendez-vous n'a été pris, le devis arrive dans **À relancer › Devis sans réponse** après 7 jours (jusqu'à 120 jours), avec le message de relance déjà écrit. Bouton « C'est réglé » pour le sortir de la liste. Un devis reçu d'un fournisseur n'est jamais compté.
- **Tri continu** : le dossier Envoyés est lu lui aussi (nouveaux devis), et chaque e-mail reçu d'un client règle ses devis en attente.
- **Fin du rattrapage** : la page `/parametres/boite-mail` liste ce qui a été trouvé, nom par nom (demandes à traiter, devis sans réponse, entretiens retrouvés, nouvelles fiches), chaque ligne menant à la fiche ou à la page où le traiter.

Supabase > **SQL Editor** : exécuter `supabase/migrations/0019_devis_sans_reponse.sql`, puis le test `supabase/tests/ia_devis.sql`. Rien à changer dans Vercel. Pour retrouver les devis d'une boîte déjà connectée : bouton « Refaire le rattrapage » en bas de `/parametres/boite-mail` (rien n'est créé en double).
