# Flo — l'assistant des artisans

**Flo aide les artisans (chauffagistes, plombiers, électriciens) à ne plus perdre de clients ni d'entretiens.** Les clients réservent en ligne, les rappels partent tout seuls, et une IA lit la boîte mail pour retrouver ce qui a été oublié : les demandes sans réponse, les devis jamais relancés, les entretiens à prévoir.

👉 **Démo en ligne : [flo-theta-gray.vercel.app/decouvrir](https://flo-theta-gray.vercel.app/decouvrir)** (bouton « Voir la démo », sans inscription)

![Le site de Flo](docs/flo-site.png)

## Pourquoi Flo

Pendant un stage chez un chauffagiste, j'ai vu les secrétaires passer des heures au téléphone pour rappeler aux clients leur entretien annuel. Flo fait ce travail à leur place.

## Ce que fait Flo

![Écrans de Flo : accueil, demandes résumées par l'IA, relances, réservation](docs/flo-ecrans.png)

| Pour qui | Ce que Flo fait |
| --- | --- |
| **Le client de l'artisan** | Réserve en ligne sur une page au nom de l'artisan (prestation, jour, matin ou après-midi, heure), reçoit un SMS de confirmation et un rappel la veille, peut annuler ou déplacer depuis un lien. |
| **L'artisan** | Agenda d'équipe (une couleur par personne), synchronisé avec Google Agenda, iPhone et Outlook. Ses moments déjà pris dans son agenda ne sont jamais proposés en ligne. |
| **La « secrétaire IA »** | Lit la boîte mail (IMAP) et retrouve les **demandes sans réponse**, les **devis envoyés jamais relancés** et les **entretiens** cachés dans les factures. Tout arrive dans « À relancer », avec le message déjà écrit. |
| **Le suivi** | Relance automatique de l'entretien annuel par SMS, demande d'avis Google, point du matin par e-mail, statistiques. |

## Technique

- **Next.js 15** (App Router, server actions) et **TypeScript**, déployé sur **Vercel** (tâches planifiées pour les rappels).
- **Supabase / PostgreSQL** : sécurité au niveau des lignes (RLS) pour isoler chaque entreprise, fonctions SQL protégées par secret, 19 migrations et leurs tests SQL.
- **IA** : API compatible OpenAI (DeepSeek ou Mistral), réponse en JSON vérifiée champ par champ avant d'être enregistrée.
- **Boîte mail** : IMAP en lecture seule (`imapflow`), mot de passe d'application chiffré en AES-256-GCM.
- **SMS et e-mails** : Brevo. **Agendas** : flux iCal (`ical.js`).
- Tests : scripts Node (dates, e-mails, IA, agendas) et tests SQL qui s'annulent à la fin.

Le code de l'application est dans [`flo/`](flo/), avec son guide d'installation : [`flo/README.md`](flo/README.md).

Les choix techniques et les bugs résolus sont expliqués dans [PROCESS.md](PROCESS.md).

## Ce que j'ai appris

Construire le produit était la partie facile. Le vrai défi, c'est de faire changer les habitudes de quelqu'un qui n'a pas le temps : un artisan sur un chantier ne veut pas d'une appli de plus. Flo est en pause pour l'instant.

## Mes autres projets

Chacun a son propre dépôt sur [mon profil GitHub](https://github.com/new-olbap) : **Abyss** (jeu Roblox d'exploration), **stock-shopify** (stock fournisseur → inventaire Shopify) et **edits** (montage automatique d'edits vidéo).

---

Créé à Bordeaux par Alexandre, lycéen, avec l'aide de l'IA (Claude) pour coder.
