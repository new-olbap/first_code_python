# Juge du live

Pendant ton live TikTok, les spectateurs tapent `!note`. L'IA juge leur profil TikTok (pseudo, photo, bio, abonnés, likes, vidéos), une voix lit le verdict, et le résultat s'affiche dans OBS avec la file d'attente.

- Il faut **te suivre** pour que `!note` marche.
- **Cadeau = on monte dans la file** : 1 coin = 1 place (une rose monte d'une place, une galaxie passe en tête). Un cadeau fait entrer dans la file même sans `!note`.
- On peut repasser plusieurs fois par live.
- Pendant chaque verdict, le chat vote : `1` = d'accord, `2` = pas d'accord (jauge à l'écran).
- Un cadeau qui fait gagner des places affiche un bandeau (« @x passe devant tout le monde avec une Galaxy ! »).
- Le **Hall of Fame** de la soirée (5 meilleurs profils) s'affiche quand la file est vide et tous les 5 verdicts. Un compteur montre combien de profils ont été jugés, par étiquette.
- Chaque étiquette a son son (joué par l'affichage) et sa voix (plus grave, plus aiguë, plus lente…).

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
3. Dans OBS : **Sources → + → Navigateur**, URL `http://localhost:3000`, largeur `1080`, hauteur `1920`. Coche **« Contrôler l'audio via OBS »** : c'est ce qui fait entendre les sons des étiquettes dans le live.
4. La voix sort par les haut-parleurs du PC : capture le son du bureau dans OBS.

Avant chaque verdict, il y a un temps de suspense (5 secondes par défaut, réglable avec `SUSPENSE_MS` dans `.env`).

## L'edit pendant l'analyse

Pendant l'analyse du profil, un « edit » prend tout l'écran : tes images défilent en plein écran, une par battement de la musique, avec des zooms et des flashs. La file réapparaît au moment du verdict.

Mets tes images (jpg, png, webp) et **un** son (mp3, ogg, wav, m4a) dans `src/edit/`. Les changements d'image se calent tout seuls sur les battements du son. Ce dossier n'est pas envoyé sur GitHub.

Les couleurs se changent en haut du fichier `src/affichage.html`, et les objets 3D qui flottent dans la liste `DECOR` du même fichier.
Pour faire flotter le logo Discord derrière les UHQ, mets une image PNG nommée `discord.png` dans `src/decor/`.

## Tests

```
npm test
```
