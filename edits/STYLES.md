# Catalogue de styles d'edits

Ce fichier garde en mémoire les styles d'edits analysés et les effets disponibles dans `monter_edit.py`.
Pour une prochaine session : « lis `edits/STYLES.md` et fais un edit avec ces images ».

Les médias (images, son) vont dans `edits/medias/`, qui n'est pas envoyé sur GitHub (dépôt public).
Seules des descriptions sont stockées ici, jamais les vidéos des autres créateurs.

---

## Ce que l'utilisateur aime / n'aime pas

- ✅ Les couleurs : étalonnage ciné teal & orange, bloom, braises orange, rouges qui ressortent.
- ✅ Une vraie progression : calme → tension → explosion → variations → frénésie → fin.
- ✅ Un effet **différent à chaque coupe** après le drop (sinon « ça fait plat »).
- ✅ Du texte 3D extrudé et légèrement incliné, **lisible**, qui **arrive en un bloc, fait un tour et repart** (pas lettre par lettre).
- ✅ **L'intro « photos empilées sur fond gris »** (v6) : très appréciée. Photos **grandes**, peu de vide autour.
- ✅ Après le drop, garder ce même langage (grandes photos qui arrivent l'une sur l'autre) : on comprend ce qui se passe.
- 💬 Retour d'un spectateur sur l'edit biographie publié : « mets des clips animés, même courts, ça rend la vidéo 100 % meilleure ».
  → Prochains edits : mélanger photos et extraits animés de l'anime (fournis par l'utilisateur dans `edits/medias/`).
- ❌ Les couleurs inversées / négatifs / dessin au trait blanc sur noir.
- ❌ Les balayages de couleur / faisceaux de lumière avec petites animations.
- ❌ Trop de chaos en même temps : glitchs + stroboscope + négatifs + vibrations = « le bordel ».
- ❌ Un texte qui tourne trop au point qu'on ne le lit plus.
- ❌ Les vibrations seules : préférer une caméra 3D qui pivote doucement.
- ❌ Après le drop, enchaîner trop d'effets différents (traînées, étirements, surimpressions…) : « on comprend pas ».
- ❌ Trop d'espace gris/blanc autour des photos.
- ❌ « Des clips qui s'enchaînent » : même avec de belles transitions, c'est plat s'il ne se passe rien **dans** le plan.

### Leçon principale (analyse image par image des références)
Dans les bons edits, **chaque plan vit** : la caméra pulse sur les demi-temps, un gros plan suit le plan large,
de la lumière ou des étincelles traversent l'image, du texte s'écrit sur le rythme, une liste défile, des blocs sautent.
Les transitions seules ne suffisent pas.

---

## Fiches des edits de référence

Chiffres mesurés : coupes détectées automatiquement (changement de plan), images vues sur des planches.

### Réf. 1 — illustrations anime, « she says I solo fiction » (29 s, 0,7 coupe/s)
- Une illustration par phrase (~0,8 s), **flou radial très fort** en entrée de chaque image.
- Image **délavée, lumineuse** (blancs qui bavent, contraste bas), passage au blanc entre les plans.
- Petits **sous-titres** des paroles au centre, sur fond noir. Numéros qui défilent (-1, -2… -15).
- Collage « fiction / literature / novel » (nuage de mots) en plein écran.

### Réf. 2 — mème Mushoku Tensei (12,5 s, 0,5 coupe/s, plus rapide dans le détail ~0,36 s)
- Sous-titres **mot par mot** dans une petite boîte noire.
- Captures de commentaires TikTok incrustées en petit.
- **Surimpressions** : deux images fondues l'une dans l'autre pendant la transition.

### Réf. 3 — « Everyone in fiction » (20,5 s, 1,7 coupe/s)
- Citation en grande serif italique avec lueur blanche.
- Fiche de **dictionnaire** (« redemption ») en plein écran.
- **Liste numérotée qui défile** en colonne par-dessus les images (texte semi-transparent).
- Surimpressions et léger flou.

### Réf. 4 — cinématique de jeu (31 s, 0,9 coupe/s)
- **Très long plan calme** (~11 s) presque immobile, puis **explosion**.
- Lumière **dorée**, **rayons** qui partent d'un point, flashs blancs, poussière.
- Fin au noir.

### Réf. 5 — dessins au crayon, « NEKSS » (10 s, très peu de coupes)
- Noir et blanc crayonné, **lents panoramiques** (de haut en bas).
- **Volets** : une image glisse par-dessus l'autre (moitié d'écran puis plein).
- Titre **griffonné** blanc, apparition rapide.

### Réf. 6 — Joker, BD noir et blanc (17,7 s, 0,7 coupe/s)
- Planches de BD **très contrastées** noir et blanc, une par ~0,5 s.
- **Un seul passage en bichromie rouge / bleu nuit** au climax (effet très fort parce qu'il est rare).
- Flashs blancs, bande de pellicule.

### Réf. 7 — manga Jujutsu Kaisen (37 s, 2,9 coupes/s)
- Cases de manga noir et blanc, **coupes très rapides**.
- **Traînées de mouvement énormes** (l'image bave dans une direction), glitchs de déformation.
- Gros plans **d'yeux**, cadrages serrés, tremblements.

### Réf. 8 — A$AP Rocky, typographie (15 s, 0,9 coupe/s)
- Fond **gris dégradé**, photos noir et blanc qui **s'empilent** une par battement, légèrement décalées.
- **Lettres géantes qui se construisent sur le rythme** : I → IL → ILM → ILMB.
- Paroles qui s'écrivent **mot par mot**, en grosses capitales, alignées à gauche ou à droite.

### Vidéo de départ (15 s)
- Mème « LARP » : une image par battement (~0,32 s), montée de 1,4 s puis passage intense.

---

## Palette d'effets de `monter_edit.py`

| Effet (nom dans le code) | Ce que ça fait | Inspiré de |
|---|---|---|
| `pile` | photos à bord blanc qui s'empilent sur fond gris | réf. 8 |
| `carte` (`rafale`) | grande photo qui arrive d'un côté par-dessus les précédentes, fond = photo floutée | réf. 8, demande |
| `plein` | image plein écran pour respirer entre deux séries de photos | — |
| `titre3d` | « ERIS » 3D extrudé (face chrome, profondeur rouge) : arrive du fond, fait un tour, fonce vers la caméra | demande |
| `impact` | flou radial + **rayons dorés** + flash | réf. 4, réf. 1 |
| `rayons` | rayons de lumière dorée plus discrets | réf. 4 |
| `trainee` / `traineev` | traînée de mouvement horizontale / verticale | réf. 7 |
| `surimpression` | fondu lumineux de l'ancienne image dans la nouvelle | réf. 2, 3 |
| `volet` | la nouvelle image glisse par-dessus l'ancienne, liseré blanc | réf. 5 |
| `nuit` | bichromie bleu nuit / rouge / rose | réf. 6 |
| `rouge` | noir et blanc sauf le rouge (cheveux, yeux) | — |
| `etirement` | étirement élastique qui rebondit | demande |
| `zoomflou` | flou de vitesse vers le centre | réf. 1 |
| `traverse` | plongée en zoom dans l'image | — |
| `tourbillon` | arrivée en tournant avec flou de rotation | — |
| `triptyque` | 3 images en bandes verticales qui glissent | — |
| `grille` | 4 images en grille, la caméra plonge dans l'une | — |
| `cercle` | ouverture en cercle avec anneau de lumière | — |
| `mots_finaux` | nom complet mot par mot, aligné à gauche | réf. 8 |
| `pouls_camera` | petit coup de zoom sur chaque demi-temps : la caméra ne s'arrête jamais | réf. 7 |
| `large` + `gros` | une image en 2 temps : plan large, puis gros plan sur le visage avec traînée | réf. 7 |
| `faisceau` | faisceau de lumière qui balaie l'image en diagonale | réf. 4 |
| `etincelles` | gerbe d'étincelles qui part au moment de la coupe | réf. 4 |
| `blocs` / `glitchgros` | des blocs de l'image sautent de leur place | réf. 7 |
| `definition` (`FICHE`) | fiche de dictionnaire « Eris » plein écran | réf. 3 |
| `legende` | phrase qui s'écrit mot par mot, un mot par temps, dans une boîte noire | réf. 1, 2, 8 |
| `liste_defilante` | liste numérotée qui défile par-dessus l'image | réf. 3 |
| `mot` | image délavée qui glisse lentement, noir et blanc sauf le rouge | réf. 1, 6 |
| toujours | étalonnage teal & orange, bloom, braises, grain fin, vignettage, caméra 3D qui pivote | — |
| retirés | `lignes` (contours blancs sur noir), `duotone` rose, `miroir`, négatifs, stroboscope | n'ont pas plu |

---

## Edit « mix » — `monter_mix.py`

Enchaîne les passages des edits aimés sur la musique de la réf. 7 (16,5 s) : photos empilées N&B sauf rouge (0–2,3 s),
ERIS lettre par lettre (2,3–4,2 s), drop : images lumineuses + citations serif en bas, puis liste qui défile (8,6–13 s),
dictionnaire « Eris », carton noir « She came back for him. ».

## Edit « fiche » — ❌ « pas fou », s'éloigne trop des styles aimés (style inventé, texte façon jeu vidéo) — `monter_fiche.py`

Musique de la réf. 7 (drop à 4,23 s), 15 s. Écriture machine « ACCESSING FILE… », chargement en N&B, flash au drop,
fiche d'Eris : photo qui change à chaque kick, stats qui se remplissent une par kick, traits, « WEAKNESS: Rudeus. »,
rang « S » qui tombe comme un tampon à 12,35 s. Lignes d'écran, léger décalage rouge/bleu sur les kicks.

## Edit « crayon » (copie de la réf. 5) — `monter_crayon.py`

Son de la réf. 5, 9 s. Images en couleur sur texture de papier, volets qui glissent (droite, puis vers le bas),
« ERIS » en contour gribouillé qui tremble et clignote (4,2 s), caméra qui descend le long d'Eris jusqu'à ses bottes.

## Edit « haters » (copie de la réf. 2) — `monter_haters.py` — « très stylé »

Mème de 7,9 s : « *Eris haters* » sur 6 images avec un faux commentaire anonyme chacune, puis les paroles mot par mot
(« … and complain about Eris »), fondus enchaînés, nuage « fiction » en mode produit + « *mediatok slop sticker* ».

## Edit « BD » (copie de la réf. 6) — `monter_bd.py`

❌ **N'a pas plu** (« ça rend pas très bien ») : le noir et blanc éteint les cheveux rouges d'Eris.

Son de la réf. 6 dans `edits/medias/bd.mp3`, format carré, 12 s. 10 images en noir et blanc de BD très contrasté,
alternance sombre / très clair, la même image passe en rouge et bleu nuit (8,13 s), sortie du noir à 10 s, fin au noir.

## Edit « solo » (copie de la réf. 1) — `monter_solo.py`

Son de la réf. 1 dans `edits/medias/solo.mp3`, format carré, 19 s. Images délavées et lumineuses, sous-titres des
paroles mot par mot dans une boîte noire, compteur -1 … -15 où chaque image sort du blanc. Nuage de mots de l'original
remplacé par une image (le nuage n'avait pas plu), aucun zoom animé.

## Edit « typo » (copie de la réf. 8) — `monter_typo.py` — « c'est incroyable »

Son de la réf. 8 dans `edits/medias/typo.mp3`, format 16:9. Instants mesurés image par image sur l'original :
photos N&B (sauf le rouge des cheveux) qui s'empilent sur fond gris (0–3,8 s), ERIS qui se construit lettre par lettre
4 fois (3,9–7,2 s), phrase mot par mot alignée à droite (7,6–9,1 s), ERIS une dernière fois (9,5–10,7 s),
phrase alignée à gauche (10,7 s → fin, tenue 1,5 s après la musique). Watermark gris foncé en haut à droite.

**Leçon : copier fidèlement un edit de référence (structure + instants mesurés) marche bien mieux qu'inventer.**
❌ Animer une image fixe (cheveux dans le vent par déformation) : abandonné, « rien ne bouge, que le visage ».

## Edit « biographie » (copie de la réf. 3) — `monter_biographie.py`

L'utilisateur adore ce style : biographie, petits textes qui apparaissent, liste de points forts à gauche.
Son de la réf. 3 dans `edits/medias/biographie.mp3`. Mêmes instants de coupe que l'original (16,45 s) :

| Temps | Plan |
|---|---|
| 0 → 2,93 s | 7 images, citation serif italique étroite au centre : « Everyone in her way » puis « Is her enemy! » (à 2,0 s) |
| 2,93 → 5,1 s | nuage de mots (sword, pride, rage, fighter, heart…) + « There’s nowhere left to run » |
| 5,1 → 6,0 s | nuage en petit au-dessus d'Eris de dos + « Run away...? » |
| 6,0 / 6,27 / 6,47 s | inserts très courts : fiche DUALITY, page « Loyalty », dictionnaire « devotion » surligné rose |
| 6,93 → 16,2 s | 25 images, liste de 75 points forts qui défile à gauche |
| 16,2 s → fin | carton noir « Wild ≠ heartless » |

Pas de faisceaux, d'étincelles ni de balayages de couleur (« le swipe de couleurs, pas fan »).

## Recette actuelle (edit Eris v9, 33 s, musique de la réf. 7)

Musique : 0–4,2 s montée douce, drop à 4,23 s (kick toutes les ~0,62 s), accalmie 24–28 s, 2e drop à 28,7 s.
Le fichier son va dans `edits/medias/musique.mp3`. Partout après le drop : `pouls_camera` + caméra 3D qui pivote.

| Chapitre | Rythme | Style | Inspiré de |
|---|---|---|---|
| 0 → 2,32 s intro | 1 photo par kick | `pile` : grandes photos empilées sur fond gris | réf. 8 |
| 2,32 → 4,23 s montée | battements de cœur | travelling corps → visage, **ERIS 3D arrive, tourne**, montée au blanc | — |
| 4,23 s drop | | ERIS fonce vers la caméra, `impact` (rayons dorés) | réf. 4 |
| 4,23 → 14,26 s | 1 coupe par kick | chaque image en 2 temps : `large` (faisceau + étincelles) puis `gros` plan | réf. 7, réf. 4 |
| 14,26 → 15,5 s | 2 kicks | fiche de dictionnaire « Eris » | réf. 3 |
| 15,5 → 24 s | 1 mot par kick | « SHE NEVER NEEDED A HERO. / SHE BECAME THE SWORD. / AND IT NEVER BREAKS. » sur images `mot`, un `nuit` à la fin | réf. 1, 6, 8 |
| 24 → 28,7 s accalmie | 2 plans lents | travelling + zoom, bandes noires, **liste qui défile** | réf. 3, 5 |
| 28,7 → 31,8 s 2e drop | 2 coupes par kick | `impact`, gros plans `yeux`, `glitchgros`, un `nuit` | réf. 7 |
| 31,8 s → fin | | portrait, `mots_finaux` ERIS / BOREAS / GREYRAT | réf. 8 |

Les autres effets de la palette restent disponibles dans le code mais ne sont plus utilisés.

Pour un autre son : `python3 edits/monter_edit.py --battements edits/medias/son.mp3`, recopier la liste dans `BEATS`,
puis placer `MONTEE`, `DROP`, `RAMPE`, `CLIMAX`, `OUTRO` sur les bons battements.
