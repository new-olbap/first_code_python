# Juge du live

Pendant ton live TikTok, les spectateurs tapent `!note`. L'IA juge leur profil TikTok (pseudo, photo, bio, abonnés, likes, vidéos), une voix lit le verdict, et le résultat s'affiche dans OBS avec la file d'attente.

- Il faut **te suivre** pour que `!note` marche.
- **Cadeau = on monte dans la file** : 1 coin = 1 place (une rose monte d'une place, une galaxie passe en tête). Un cadeau fait entrer dans la file même sans `!note`.
- On peut repasser plusieurs fois par live.

## Installation (Windows, une seule fois)

1. Installe **Node.js** (version LTS) : https://nodejs.org
2. Télécharge ce dossier `live-juge`, ouvre un terminal dedans et tape :
   ```
   npm install
   ```
3. Copie `.env.example` en `.env` et remplis :
   - `TIKTOK_PSEUDO` : ton pseudo TikTok, sans le @
   - `ANTHROPIC_API_KEY` : ta clé, créée sur https://console.anthropic.com (ajoute un peu de crédit)
   - `MODELE` : `claude-opus-5-5` (meilleurs jugements, environ 1,5 centime par jugement) ou `claude-haiku-5-5` (environ 40 fois moins cher)

## Pendant le live

1. Lance ton live.
2. Dans le terminal : `npm start`
3. Dans OBS : **Sources → + → Navigateur**, URL `http://localhost:3000`, largeur `1080`, hauteur `1920`. Coche « Contrôler l'audio via OBS » si tu veux.
4. La voix sort par les haut-parleurs du PC : capture le son du bureau dans OBS.

Avant chaque verdict, il y a un temps de suspense (5 secondes par défaut, réglable avec `SUSPENSE_MS` dans `.env`).

Les couleurs se changent en haut du fichier `src/affichage.html`, et les objets 3D qui flottent dans la liste `DECOR` du même fichier.
Pour faire flotter le logo Discord derrière les UHQ, mets une image PNG nommée `discord.png` dans `src/decor/`.

## Tests

```
npm test
```
