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
- ✅ Du texte 3D extrudé et légèrement incliné, **lisible** (lettres qui arrivent une par une).
- ❌ Les couleurs inversées / négatifs / dessin au trait blanc sur noir.
- ❌ Trop de chaos en même temps : glitchs + stroboscope + négatifs + vibrations = « le bordel ».
- ❌ Un texte qui tourne trop au point qu'on ne le lit plus.
- ❌ Les vibrations seules : préférer une caméra 3D qui pivote doucement.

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
| `titre3d` | lettres 3D extrudées (face chrome, profondeur rouge) qui arrivent une par une | réf. 8 + demande |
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
| toujours | étalonnage teal & orange, bloom, braises, grain fin, vignettage, caméra 3D qui pivote | — |
| retirés | `lignes` (contours blancs sur noir), `duotone` rose, `miroir`, négatifs, stroboscope | n'ont pas plu |

---

## Recette actuelle (edit Eris v6, 11,6 s, son « LARP »)

| Moment | Rythme | Effets |
|---|---|---|
| 0 → 2,23 s intro | 1 photo par battement | `pile` sur fond gris, calme |
| 2,23 → 3,67 s montée | battements de cœur | travelling du corps au visage, fond sombre, **ERIS 3D lettre par lettre** sur chaque battement de cœur, montée au blanc |
| 3,67 s drop | | les lettres foncent vers la caméra, `impact` (rayons dorés) |
| 3,67 → 7,11 s drop | 2 coupes / battement | `trainee`, `surimpression`, `rouge`, `etirement`, `zoomflou`, `rayons`… un effet différent à chaque coupe |
| 7,11 → 9,43 s rampe | 1 coupe / battement | `volet`, `traverse`, `triptyque`, `tourbillon` |
| 9,43 → 10,94 s climax | 2 coupes / battement | `nuit` (rare et fort), `trainee`, `cercle`, `grille` |
| 10,94 s → fin | | dernier portrait, `mots_finaux` ERIS / BOREAS / GREYRAT, fondu |

Pour un autre son : `python3 edits/monter_edit.py --battements edits/medias/son.mp3`, recopier la liste dans `BEATS`,
puis placer `MONTEE`, `DROP`, `RAMPE`, `CLIMAX`, `OUTRO` sur les bons battements.
