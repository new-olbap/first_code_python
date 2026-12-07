# Comment Flo a été construit

Flo a été construit en binôme avec Claude (Claude Code). Je décidais quoi construire, je testais en vrai et je remontais les problèmes ; Claude écrivait le code, les tests et la documentation. Ce fichier garde les choix importants et les bugs résolus, pour comprendre le projet sans relire tout l'historique.

## Les choix techniques

| Choix | Pourquoi | Ce qui a été écarté |
| --- | --- | --- |
| **Next.js (App Router, server actions)** | Un seul projet pour le site, l'application et les actions côté serveur. | Une API séparée, plus longue à maintenir seul. |
| **Supabase / PostgreSQL avec sécurité par ligne (RLS)** | Chaque entreprise ne voit que ses données, même en cas de bug dans le code : la règle est dans la base. | Filtrer seulement dans le code. |
| **Fonctions SQL protégées par un secret** pour les tâches planifiées et la réception d'e-mails | Le serveur n'a jamais la clé « administrateur » de la base. | Mettre la clé de service dans Vercel. |
| **Migrations numérotées + un test SQL par migration**, qui s'annule à la fin | On peut rejouer la base de zéro et vérifier chaque règle (isolation, doublons, démo en lecture seule). | Modifier la base à la main. |
| **Démo publique en lecture seule** par des règles RLS « restrictives » | N'importe qui peut essayer, personne ne peut rien casser. | Une copie de la base pour la démo. |
| **Agendas Google, iPhone, Outlook par lien iCal**, seulement les heures occupées | Rien à installer, et Flo ne lit jamais le contenu des rendez-vous. | Les API Google/Microsoft, avec validation longue. |
| **Boîte mail lue en IMAP** avec un mot de passe d'application chiffré (AES-256-GCM, clé seulement dans Vercel) | Marche avec Gmail, Orange, SFR, Free, OVH… sans audit. | « Se connecter avec Google » : Google exige un audit de sécurité payant pour lire des e-mails. |
| **IA via une API compatible OpenAI** (DeepSeek par défaut, Mistral possible) | On change de fournisseur avec une variable. | Une IA codée en dur. |
| **Réponse de l'IA vérifiée champ par champ** (identifiants, e-mails, téléphones, dates, montants) | On ne fait jamais confiance à ce que l'IA renvoie, ni au contenu des e-mails. | Enregistrer la réponse telle quelle. |
| **Seuls les serveurs connus sont contactés** (agendas, messageries) | Le serveur ne va pas chercher n'importe quelle adresse donnée par un utilisateur. | Accepter toute adresse. |

## Les bugs résolus (une sélection)

| Problème | Cause | Correction |
| --- | --- | --- |
| Erreur SQL « invalid repetition count » | Une expression `{1,1500}` dépasse la limite de 255 de PostgreSQL. | Vérifier la longueur avec `length()`, et `+` dans l'expression. |
| L'agenda Google n'affichait que 78 rendez-vous sur 165 | Le flux ne contenait que les rendez-vous de la personne. | Un second flux pour toute l'équipe. |
| En production, « fonction introuvable » alors que les tables existaient | La migration avait été collée en partie depuis un téléphone. | Recoller la fin, recharger le cache de l'API (`notify pgrst`), et afficher désormais la cause exacte de l'erreur. |
| La réponse de l'artisan devenait une nouvelle demande | Flo lit aussi le dossier Envoyés, et la réponse cite la question du client. | Seuls les e-mails reçus peuvent créer une demande à traiter. |
| Des e-mails arrivés pendant le rattrapage pouvaient être sautés | La position dans la boîte n'était notée qu'à la fin. | Elle est notée au début du rattrapage (trouvé par un test de bout en bout sur un faux serveur IMAP). |
| Une coupure du serveur mail pouvait arrêter le serveur de Flo | Un événement « error » de la connexion IMAP n'était pas écouté. | Un écouteur d'erreur sur chaque connexion. |
| Un devis envoyé par un fournisseur aurait compté comme un devis de l'artisan | L'IA reconnaît un devis sans savoir qui l'a envoyé. | Un devis ne compte que s'il vient du dossier Envoyés. |
| Un lien d'invitation secret était lisible dans une vidéo tuto | La capture d'écran montrait la vraie page Équipe. | Masqué avant la capture, et l'invitation annulée. |
| Des fiches clients s'appelaient « Contact e-mail » | Le texte de l'e-mail ne contenait pas de nom. | Flo reprend le nom affiché à côté de l'adresse. |

## Comment c'est testé

- **15 tests SQL** : isolation entre entreprises, réservation, démo en lecture seule, rappels, IA de la boîte mail, devis sans réponse.
- **Scripts Node** : dates, lecture des e-mails, agendas iCal, SMS, réponses de l'IA, chiffrement.
- **Test de bout en bout de la boîte mail** sur un faux serveur IMAP (TLS) avec une IA simulée : rattrapage, réponses déjà faites, devis d'un fournisseur ignoré, nouveaux e-mails, mot de passe refusé.
- **Tests en vrai** sur une boîte Gmail de test, avec des captures envoyées à chaque étape.

## Ce que j'en retiens

- Construire avec une IA va vite, mais il faut **tester en vrai** : les bugs les plus importants (réponse prise pour une demande, migration à moitié collée) ne sont apparus qu'avec une vraie boîte mail et un vrai téléphone.
- Construire le produit était la partie facile. **Le plus dur, c'est l'adoption** : un artisan sur un chantier ne veut pas changer ses habitudes pour une appli de plus.
