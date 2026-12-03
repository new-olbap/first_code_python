"""Edit « biographie » (copie du style de la réf. 3 de STYLES.md) : citations, nuage de mots, fiches, dictionnaire,
liste de points forts qui défile à gauche, carton final. Mêmes instants de coupe que l'original.

    python3 edits/monter_biographie.py sortie.mp4

Médias dans edits/medias/ (non versionné) : edit1.jpg … edit24.jpg et biographie.mp3 (le son de la réf. 3).
"""
import bisect, math, subprocess, sys
from pathlib import Path
from multiprocessing import Pool
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

MEDIAS = Path(__file__).parent / 'medias'
SON = MEDIAS / 'biographie.mp3'
SORTIE = sys.argv[1] if len(sys.argv) > 1 else 'biographie.mp4'
T, FPS, FIN = 1080, 60, 18.7
FIN_MUSIQUE = 16.45  # le son s'arrête ici ; le carton final reste ensuite à l'écran
SERIF = '/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf'
SERIF_IT = '/usr/share/fonts/truetype/liberation/LiberationSerif-Italic.ttf'
SERIF_GRAS = '/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf'
SANS_GRAS = '/usr/share/fonts/opentype/inter/InterDisplay-ExtraBold.otf'

# (fichier, centre du cadrage x, y)
IMAGES = [('edit1.jpg', .5, .3), ('edit2.jpg', .5, .45), ('edit3.jpg', .5, .2), ('edit4.jpg', .5, .4), ('edit5.jpg', .4, .45),
          ('edit6.jpg', .5, .4), ('edit7.jpg', .5, .45), ('edit8.jpg', .5, .4), ('edit9.jpg', .5, .45),
          ('edit10.jpg', .55, .38), ('edit11.jpg', .5, .45), ('edit12.jpg', .6, .25), ('edit13.jpg', .45, .2), ('edit14.jpg', .55, .4),
          ('edit15.jpg', .45, .45), ('edit16.jpg', .5, .3), ('edit17.jpg', .5, .3), ('edit18.jpg', .4, .3), ('edit19.jpg', .6, .35),
          ('edit20.jpg', .5, .22), ('edit21.jpg', .5, .35), ('edit22.jpg', .5, .35), ('edit23.jpg', .45, .25), ('edit24.jpg', .55, .25)]

# ---------- Montage : (début, type de plan, image) aux instants de coupe mesurés sur l'original ----------
LISTE_COUPES = [6.933, 7.3, 7.6, 7.867, 8.133, 8.533, 8.967, 9.433, 9.833, 10.033, 10.3, 10.7, 11.133, 11.5, 12.1, 12.433,
                12.933, 13.367, 13.767, 14.2, 14.433, 14.767, 15.1, 15.6, 15.967]
_ordre_liste = [13, 0, 9, 19, 7, 21, 4, 17, 2, 22, 5, 10, 20, 6, 23, 13, 0, 9, 19, 7, 21, 4, 17, 22, 5]
PLANS = ([(c, 'citation', i) for c, i in zip([0, .5, .967, 1.367, 1.767, 2.133, 2.6], [3, 18, 1, 11, 8, 16, 12])]
         + [(2.933, 'nuage', 15), (5.1, 'nuage2', 14), (6.0, 'carte', 14), (6.267, 'page', None), (6.467, 'dico', None)]
         + [(c, 'liste', i) for c, i in zip(LISTE_COUPES, _ordre_liste)]
         + [(16.2, 'fin', None)])
DEBUTS = [p[0] for p in PLANS]


# ---------- Images : nettes, contrastées, légère lueur (le rendu de la réf. 3) ----------
def preparer(f):
    im = Image.open(MEDIAS / f).convert('RGB')
    if min(im.size) < 1300:
        k = 1300 / min(im.size)
        im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
    im = im.filter(ImageFilter.UnsharpMask(3, 110, 2))
    a = np.asarray(im, np.float32) / 255
    lum = a @ np.array([.299, .587, .114], np.float32)
    a = lum[..., None] + (a - lum[..., None]) * 1.15
    a = np.clip(a, 0, 1)
    a = a * a * (3 - 2 * a) * .45 + a * .55
    return Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8))


SOURCES = [preparer(f) for f, _, _ in IMAGES]


def cadre(i, zoom, fy=None):
    im, (_, fx, fy0) = SOURCES[i], IMAGES[i]
    w, h = im.size
    c = min(w, h) / zoom
    x0 = min(max(fx * w - c / 2, 0), w - c)
    y0 = min(max((fy0 if fy is None else fy) * h - c / 2, 0), h - c)
    return np.asarray(im.resize((T, T), Image.BILINEAR, box=(x0, y0, x0 + c, y0 + c)), np.float32)


def lueur(img, force=.35):
    petit = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).resize((270, 270))
    b = np.clip((np.asarray(petit, np.float32) - 160) / 95, 0, 1) * 255
    b = Image.fromarray(b.astype(np.uint8)).filter(ImageFilter.GaussianBlur(8)).resize((T, T), Image.BILINEAR)
    return img + np.asarray(b, np.float32) * force


def poser(img, rgba, x, y):
    """Colle un calque RGBA (numpy) en (x, y) coin haut-gauche, en le coupant aux bords."""
    h, w = rgba.shape[:2]
    X0, Y0, X1, Y1 = max(x, 0), max(y, 0), min(x + w, T), min(y + h, T)
    if X1 <= X0 or Y1 <= Y0: return img
    part = rgba[Y0 - y:Y1 - y, X0 - x:X1 - x]
    a = part[..., 3:] / 255
    img[Y0:Y1, X0:X1] = img[Y0:Y1, X0:X1] * (1 - a) + part[..., :3] * a
    return img


def citation(texte, taille=112, serrage=.72):
    """Citation en serif italique étroite, blanche, avec ombre douce (comme « Everyone in fiction »)."""
    f = ImageFont.truetype(SERIF_IT, taille)
    w = int(f.getlength(texte)) + 80
    m = Image.new('L', (w, int(taille * 1.6)), 0)
    ImageDraw.Draw(m).text((40, m.height / 2), texte, font=f, fill=255, anchor='lm')
    m = m.resize((int(w * serrage), m.height), Image.LANCZOS)  # lettres resserrées
    ombre = np.asarray(m.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(14)), np.float32) / 255
    net = np.asarray(m, np.float32) / 255
    alpha = np.maximum(net, np.clip(ombre * 2.0, 0, 1) * .68)
    rgb = net[..., None] * 255  # blanc sur ombre noire
    return np.dstack([rgb.repeat(3, 2), alpha * 255]).astype(np.float32)


CIT_1, CIT_2 = citation('“Everyone in her way”'), citation('“Is her enemy!”')
CIT_3, CIT_4 = citation('“There’s nowhere left to run”', 118), citation('“Run away...?”', 108)
CIT_FIN = citation('Wild ≠ heartless', 104, .8)


def watermark(texte):
    """Pseudo en petit, blanc semi-transparent avec une légère ombre (en haut à droite : la liste défile à gauche et les boutons TikTok sont en bas)."""
    f = ImageFont.truetype(SANS_GRAS, 34)
    m = Image.new('L', (int(f.getlength(texte)) + 40, 70), 0)
    ImageDraw.Draw(m).text((20, 35), texte, font=f, fill=255, anchor='lm')
    net = np.asarray(m, np.float32) / 255
    ombre = np.asarray(m.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(3)), np.float32) / 255
    alpha = np.maximum(net * .75, np.clip(ombre * 1.5, 0, 1) * .45)
    return np.dstack([np.repeat(net[..., None] * 255, 3, 2), alpha * 255]).astype(np.float32)


WATERMARK = watermark('@xefixx')




def petite_carte():
    """Petite fiche blanche posée sur l'image (comme « DUALITY »)."""
    im = Image.new('RGB', (560, 520), (250, 249, 246))
    d = ImageDraw.Draw(im)
    d.text((40, 36), 'DUALITY', font=ImageFont.truetype(SERIF_GRAS, 48), fill=(30, 30, 30))
    lignes = ['Duality is the coexistence of two', 'opposite natures in one person:', 'the noble daughter of a great', 'house and the wild swordswoman.',
              '', 'One is taught. The other is born.', 'She learned to carry both.']
    for i, l in enumerate(lignes):
        d.text((40, 120 + i * 40), l, font=ImageFont.truetype(SERIF, 30), fill=(50, 50, 50))
    d.ellipse((500, 460, 524, 484), fill=(235, 110, 40))
    return np.dstack([np.asarray(im, np.float32), np.full((520, 560), 255, np.float32)])


CARTE = petite_carte()


def page_texte():
    """Page entière de texte (comme « Reciprocal Altruism »)."""
    im = Image.new('RGB', (T, T), (252, 252, 250))
    d = ImageDraw.Draw(im)
    d.text((T / 2, 150), 'Loyalty', font=ImageFont.truetype(SERIF, 72), fill=(20, 20, 20), anchor='mm')
    blocs = [('•', ['the choice to stay beside someone', 'even when it costs everything.']),
             ('–', ['Shown in actions rather than words;', 'rarely explained, never abandoned.']),
             ('–', ['Grows stronger with distance and', 'time apart instead of fading.']),
             ('–', ['In some people it looks like anger.', 'Look closer: it is devotion.'])]
    y = 280
    for puce, lignes in blocs:
        d.text((140, y), puce, font=ImageFont.truetype(SERIF, 44), fill=(30, 30, 30))
        for l in lignes:
            d.text((190, y), l, font=ImageFont.truetype(SERIF, 42), fill=(30, 30, 30))
            y += 56
        y += 34
    return np.asarray(im, np.float32)


PAGE = page_texte()


def entree_dico():
    """Définition de dictionnaire avec un mot surligné en rose (comme « redemption »)."""
    im = Image.new('RGB', (T, T), (250, 248, 247))
    d = ImageDraw.Draw(im)
    d.text((130, 300), 'noun', font=ImageFont.truetype(SERIF, 40), fill=(60, 60, 60))
    d.text((130, 350), ': the act of dedicating oneself entirely to a person', font=ImageFont.truetype(SERIF_IT, 40), fill=(40, 40, 40))
    surligne = Image.new('L', (T, T), 0)
    ImageDraw.Draw(surligne).rounded_rectangle((110, 445, 700, 575), 30, fill=255)
    m = np.asarray(surligne.filter(ImageFilter.GaussianBlur(6)), np.float32)[..., None] / 255
    a = np.asarray(im, np.float32)
    a = a * (1 - m * .85) + np.array([240, 90, 120], np.float32) * m * .85
    im = Image.fromarray(a.astype(np.uint8))
    d = ImageDraw.Draw(im)
    f = ImageFont.truetype(SANS_GRAS, 130)
    mot = Image.new('L', (900, 180), 0)
    ImageDraw.Draw(mot).text((0, 90), 'devotion', font=f, fill=255, anchor='lm')
    mot = mot.resize((int(900 * .8), 180), Image.LANCZOS)  # police étroite
    im.paste((25, 25, 25), (130, 420), mot)
    d.text((130, 620), 'de·vo·tion / di-ˈvō-shən', font=ImageFont.truetype(SERIF_IT, 64), fill=(30, 30, 30))
    flou = Image.new('RGB', (T, 300), (250, 248, 247))
    for i, l in enumerate(['to love someone so much that you would cross', 'the world, and wait years, just to stand beside them']):
        ImageDraw.Draw(flou).text((130, 30 + i * 60), l, font=ImageFont.truetype(SERIF, 42), fill=(80, 80, 80))
    im.paste(flou.filter(ImageFilter.GaussianBlur(3)), (0, 740))
    return np.asarray(im, np.float32)


DICO = entree_dico()

# Points forts qui défilent à gauche (comme la liste 1 à 100).
POINTS = ['Pride', 'Anger', 'Stubbornness', 'Courage', 'Instinct', 'Honesty', 'Loyalty', 'Impatience', 'Learning to read',
          'Learning manners', 'The sword', 'Discipline', 'Training', 'Rivalry', 'Losing', 'Getting back up', 'Fear', 'Hiding fear',
          'Family', 'Losing family', 'Grief', 'Growing up', 'Strength', 'Protecting someone', 'Promises', 'Waiting', 'Patience',
          'Love', 'Saying it badly', 'Jealousy', 'Devotion', 'Sacrifice', 'Distance', 'Self-doubt', 'Becoming worthy', 'Hard work',
          'Scars', 'Resilience', 'Fighting fate', 'Choosing her own path', 'Never running away', 'Facing stronger enemies',
          'Hunger for power', 'Respect', 'Honor', 'Pride as armor', 'Vulnerability', 'Trust', 'Friendship', 'Teachers',
          'Learning from defeat', 'Speed', 'Ferocity', 'Focus', 'Silence', 'Coming back', 'Keeping her word', 'Reunion',
          'Acceptance', 'Partnership', 'Peace', 'Fury, tamed', 'Gentleness', 'Being herself', 'Wildness', 'Nobility', 'Duality',
          'Instinct over thought', 'Action over words', 'The courage to love', 'Living without regret', 'A girl who changed',
          'A sword that protects', 'Strength is not coldness', 'A heart that burns']
_fl = ImageFont.truetype(SERIF, 34)
LISTE = Image.new('L', (470, 48 * len(POINTS) + 2 * T), 0)
_y = T * .55
for _i, _p in enumerate(POINTS):
    ImageDraw.Draw(LISTE).text((0, _y), f'{_i + 1}. {_p}', font=_fl, fill=255)
    _y += 48
LISTE_OMBRE = LISTE.filter(ImageFilter.GaussianBlur(4))
VITESSE = (_y - T * .55) / (FIN_MUSIQUE - .25 - LISTE_COUPES[0])  # toute la liste défile jusqu'à la fin


def liste(img, t):
    y = int((t - LISTE_COUPES[0]) * VITESSE)
    m = np.asarray(LISTE.crop((0, y, 470, y + T)), np.float32)[..., None] / 255
    o = np.asarray(LISTE_OMBRE.crop((0, y, 470, y + T)), np.float32)[..., None] / 255
    zone = img[:, 50:520]
    zone = zone * (1 - o * .55)  # ombre légère pour lire sur les images claires
    img[:, 50:520] = zone * (1 - m) + 255 * m
    return img


# ---------- Une image de la vidéo ----------
def rendu(n):
    t = n / FPS
    k = bisect.bisect_right(DEBUTS, t) - 1
    debut, genre, i = PLANS[k]
    fin = DEBUTS[k + 1] if k + 1 < len(DEBUTS) else FIN
    u, dur = t - debut, fin - debut

    if genre in ('citation', 'liste'):
        img = lueur(cadre(i, 1.04))
        if genre == 'citation': img = poser(img, CIT_1 if t < 2.0 else CIT_2, T // 2 - (CIT_1 if t < 2.0 else CIT_2).shape[1] // 2, int(T * .74))
        else: img = liste(img, t)
    elif genre == 'nuage':
        img = lueur(cadre(15, 1.0))  # Eris qui court
        img = poser(img, CIT_3, T // 2 - CIT_3.shape[1] // 2, int(T * .74))
    elif genre in ('nuage2', 'carte'):
        # Eris de dos, « Run away...? »
        img = lueur(cadre(14, 1.0, fy=.5), .25)
        img = poser(img, CIT_4, T // 2 - CIT_4.shape[1] // 2, int(T * .74))
        if genre == 'carte': img = poser(img, CARTE, 260, 300)
    elif genre == 'page':
        img = PAGE.copy()
    elif genre == 'dico':
        img = DICO.copy()
    else:  # carton final
        img = np.zeros((T, T, 3), np.float32)
        img = poser(img, CIT_FIN, T // 2 - CIT_FIN.shape[1] // 2, T // 2 - CIT_FIN.shape[0] // 2)

    img = poser(img, WATERMARK, T - WATERMARK.shape[1] - 24, 24)
    img += np.repeat(np.repeat(np.random.default_rng(n).normal(0, 3, (T // 2, T // 2, 1)), 2, 0), 2, 1).astype(np.float32)
    if t > FIN - .4: img *= max(0, (FIN - t) / .4)
    return np.clip(img, 0, 255).astype(np.uint8).tobytes()


if __name__ == '__main__':
    ff = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{T}x{T}', '-r', str(FPS), '-i', '-',
                           '-i', str(SON), '-map', '0:v', '-map', '1:a', '-af', f'atrim=0:{FIN_MUSIQUE},afade=t=out:st={FIN_MUSIQUE - .15:.2f}:d=0.15,apad',
                           '-c:v', 'libx264', '-crf', '20', '-preset', 'slow', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '192k',
                           '-movflags', '+faststart', '-t', str(FIN), SORTIE], stdin=subprocess.PIPE)
    with Pool(4) as pool:
        for octets in pool.imap(rendu, range(int(FIN * FPS)), chunksize=6):
            ff.stdin.write(octets)
    ff.stdin.close()
    ff.wait()
    print('ok', SORTIE)
