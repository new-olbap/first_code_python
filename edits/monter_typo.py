"""Edit « typo » : copie du style de la réf. 8 (photos N&B qui s'empilent sur fond gris, lettres géantes qui se
construisent sur le rythme, phrases mot par mot), avec Eris. Mêmes instants que l'original, mesurés image par image.

    python3 edits/monter_typo.py sortie.mp4

Médias dans edits/medias/ (non versionné) : edit1.jpg … edit24.jpg et typo.mp3 (le son de la réf. 8).
"""
import bisect, math, subprocess, sys
from pathlib import Path
from multiprocessing import Pool
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

MEDIAS = Path(__file__).parent / 'medias'
SON = MEDIAS / 'typo.mp3'
SORTIE = sys.argv[1] if len(sys.argv) > 1 else 'typo.mp4'
W, H, FPS = 1920, 1080, 30
FIN_MUSIQUE, FIN = 12.75, 14.2  # la dernière phrase reste à l'écran après la musique
LETTRES_POLICE = '/usr/share/fonts/opentype/inter/InterDisplay-Black.otf'
PHRASE_POLICE = '/usr/share/fonts/opentype/inter/InterDisplay-ExtraBold.otf'
MOT = 'ERIS'

# (fichier, centre du visage x, y)
IMAGES = {3: ('edit4.jpg', .5, .4), 18: ('edit19.jpg', .6, .35), 1: ('edit2.jpg', .5, .45), 11: ('edit12.jpg', .6, .25),
          8: ('edit9.jpg', .5, .45), 16: ('edit17.jpg', .5, .3), 12: ('edit13.jpg', .45, .2), 15: ('edit16.jpg', .5, .3),
          14: ('edit15.jpg', .45, .4), 0: ('edit1.jpg', .5, .3), 9: ('edit10.jpg', .55, .38), 19: ('edit20.jpg', .5, .22),
          7: ('edit8.jpg', .5, .4), 21: ('edit22.jpg', .5, .35), 4: ('edit5.jpg', .4, .45), 17: ('edit18.jpg', .4, .3),
          22: ('edit23.jpg', .45, .25), 5: ('edit6.jpg', .5, .4), 10: ('edit11.jpg', .5, .45)}
ORDRE = list(IMAGES)

# ---------- Instants mesurés sur l'original ----------
PHOTOS = [0, .40, .60, .77, .97, 1.13, 1.33, 1.53, 1.70, 1.90, 2.07, 2.27, 2.43, 2.63, 2.83, 3.03, 3.23, 3.43, 3.63]
# Un cycle de lettres : instants E, ER, ERI, ERIS ; hauteur des lettres ; x du mot ; où apparaît le « E » seul (None = au même endroit)
CYCLES = [([3.90, 4.17, 4.47, 4.67], .55, .27, None),
          ([4.77, 5.07, 5.23, 5.40], .42, .18, (.80, .30)),
          ([5.63, 5.80, 5.97, 6.13], .72, .02, None),
          ([6.37, 6.63, 6.87, 7.00], .55, .10, (.82, .32)),
          ([9.53, 9.83, 10.10, 10.30], .55, .10, (.78, .45))]
FIN_CYCLE = {7.00: 7.17, 10.30: 10.73}
PHRASE_1 = ([7.60, 7.83, 7.93, 8.30, 8.40, 8.70, 8.93, 9.07], ['SHE LEFT', 'TO BECOME', 'STRONG ENOUGH', 'FOR HIM'], 'droite')
PHRASE_2 = ([10.73, 11.17, 11.30, 11.43, 11.67, 11.87, 12.10, 12.33], ['BUT WOULD YOU', 'WAIT YEARS FOR', 'LOVE TOO?'], 'gauche')

# ---------- Fond gris avec vignette, comme l'original ----------
_yy, _xx = np.mgrid[0:H, 0:W].astype(np.float32)
_d = np.hypot((_xx - W / 2) / (W / 2), (_yy - H / 2) / (H / 2))
FOND = np.repeat(np.clip(238 - 38 * _d ** 2, 0, 255)[..., None], 3, 2).astype(np.float32)


# ---------- Photos : noir et blanc contrasté, sauf le rouge des cheveux ----------
def preparer(f):
    a = np.asarray(Image.open(MEDIAS / f).convert('RGB'), np.float32)
    g = (a @ np.array([.299, .587, .114], np.float32))[..., None]
    g = np.clip((g - 128) * 1.35 + 128, 0, 255)
    r, gr, b = a[..., :1], a[..., 1:2], a[..., 2:3]
    rouge = np.clip((r - np.maximum(gr, b) - 50) / 70, 0, 1)
    rouge = np.asarray(Image.fromarray((rouge[..., 0] * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(2)), np.float32)[..., None] / 255
    teinte = g * np.array([1.05, .28, .25], np.float32) + np.array([30, 0, 0], np.float32)
    return Image.fromarray(np.clip(g * (1 - rouge) + teinte * rouge, 0, 255).astype(np.uint8))


SOURCES = {i: preparer(f) for i, (f, _, _) in IMAGES.items()}


def photo(i, w, h):
    """Recadre la photo i en w x h autour du visage."""
    im, (_, fx, fy) = SOURCES[i], IMAGES[i]
    iw, ih = im.size
    k = max(w / iw, h / ih)
    cw, ch = w / k, h / k
    x0 = min(max(fx * iw - cw / 2, 0), iw - cw)
    y0 = min(max(fy * ih - ch / 2, 0), ih - ch)
    return im.resize((w, h), Image.LANCZOS, box=(x0, y0, x0 + cw, y0 + ch))


def _placement(j):
    """Taille et position de la j-ième photo : alternance de grands cadres larges et de cadres plus étroits par-dessus."""
    g = np.random.default_rng(j * 13 + 1)
    if j < 2: w, h = int(W * .2), int(H * .7)
    elif j % 3 == 0: w, h = int(W * g.uniform(.62, .7)), int(H * g.uniform(.66, .74))
    else: w, h = int(W * g.uniform(.28, .4)), int(H * g.uniform(.6, .75))
    x = int(W / 2 - w / 2 + (0 if j < 2 or j % 3 == 0 else g.uniform(-.12, .12) * W))
    y = int(H * .42 - h / 2 + g.uniform(-.04, .06) * H)
    return w, h, x, y


PLACES = [_placement(j) for j in range(len(PHOTOS))]
CARTES = [np.asarray(photo(ORDRE[j], w, h), np.float32) for j, (w, h, _, _) in enumerate(PLACES)]


def pile(t):
    img = FOND.copy()
    k = bisect.bisect_right(PHOTOS, t) - 1
    for j in range(max(0, k - 3), k + 1):  # les 4 dernières photos restent visibles en dessous
        w, h, x, y = PLACES[j]
        img[y:y + h, x:x + w] = CARTES[j]
    return img


# ---------- Lettres géantes ----------
def lettres(texte, hauteur):
    """Calque (0..1) du texte en lettres noires épaisses, hauteur de capitale = hauteur."""
    f = ImageFont.truetype(LETTRES_POLICE, int(hauteur * 1.37))
    w = int(f.getlength(texte)) + 20
    m = Image.new('L', (w, int(hauteur * 1.5)), 0)
    ImageDraw.Draw(m).text((10, m.height / 2), texte, font=f, fill=255, anchor='lm')
    return m.crop(m.getbbox()) if m.getbbox() else m


def coller(img, masque, x, y, flou=0., couleur=24):
    if flou > .5: masque = masque.filter(ImageFilter.GaussianBlur(flou))
    a = np.asarray(masque, np.float32)[..., None] / 255
    h, w = a.shape[:2]
    X0, Y0, X1, Y1 = max(x, 0), max(y, 0), min(x + w, W), min(y + h, H)
    if X1 > X0 and Y1 > Y0:
        a = a[Y0 - y:Y1 - y, X0 - x:X1 - x]
        img[Y0:Y1, X0:X1] = img[Y0:Y1, X0:X1] * (1 - a) + couleur * a
    return img


def cycle(img, t, temps, haut, xmot, seul):
    n = bisect.bisect_right(temps, t)  # nombre de lettres affichées
    texte = MOT[:n]
    h = int(H * haut)
    if xmot > .05:  # le mot entier doit tenir dans l'écran (sauf le cycle géant, coupé exprès comme l'original)
        h = min(h, int(h * W * (.94 - xmot) / lettres(MOT, h).width))
    flou = 10 * math.exp(-(t - temps[n - 1]) / .05)  # la lettre arrive avec un flou de mouvement
    if n == 1 and seul:
        x, y = int(W * seul[0]), int(H * seul[1])
        return coller(img, lettres('E', int(h * .55)), x, y, flou)
    m = lettres(texte, h)
    return coller(img, m, int(W * xmot), int(H * .5 - m.height / 2), flou)


# ---------- Phrases mot par mot ----------
POLICE_PHRASE = ImageFont.truetype(PHRASE_POLICE, 72)


def phrase(img, t, temps, lignes, cote):
    n = bisect.bisect_right(temps, t)
    mots = ' '.join(lignes).split()[:n]
    pil = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(pil)
    reste, y = list(mots), H * (.36 if cote == 'droite' else .14)
    for l in lignes:
        lm = l.split()
        pris, reste = reste[:len(lm)], reste[len(lm):]
        if not pris: break
        txt = ' '.join(pris)
        if cote == 'droite':  # alignée à droite : la ligne finale prend sa place, les mots arrivent de gauche à droite
            x = W * .9 - POLICE_PHRASE.getlength(l)
            d.text((x, y), txt, font=POLICE_PHRASE, fill=(26, 26, 26))
        else:
            d.text((W * .06, y), txt, font=POLICE_PHRASE, fill=(26, 26, 26))
        y += 86
    return np.asarray(pil, np.float32)


def _watermark():
    f = ImageFont.truetype(PHRASE_POLICE, 34)
    m = Image.new('L', (int(f.getlength('@xefixx')) + 20, 60), 0)
    ImageDraw.Draw(m).text((10, 30), '@xefixx', font=f, fill=255, anchor='lm')
    return m


WATERMARK = _watermark()


# ---------- Une image de la vidéo ----------
def rendu(n):
    t = n / FPS
    img = FOND.copy()
    if t < CYCLES[0][0][0]:
        img = pile(t)
    elif t < PHRASE_1[0][0] - .4:
        for temps, haut, xm, seul in CYCLES[:4]:
            fin = FIN_CYCLE.get(temps[-1], None)
            suivant = next((c[0][0] for c in CYCLES if c[0][0] > temps[0]), 99)
            if temps[0] <= t < min(suivant, fin or 99): img = cycle(img, t, temps, haut, xm, seul)
    elif t < CYCLES[4][0][0]:
        if t >= PHRASE_1[0][0]: img = phrase(img, t, *PHRASE_1)
    elif t < PHRASE_2[0][0]:
        img = cycle(img, t, *CYCLES[4])
    else:
        img = phrase(img, t, *PHRASE_2)
    img = coller(img, WATERMARK, W - WATERMARK.width - 30, 24, 0, 90)
    img += np.random.default_rng(n).normal(0, 2.5, (H, W, 1)).astype(np.float32)  # léger grain
    if t > FIN - .4: img *= max(0, (FIN - t) / .4)
    return np.clip(img, 0, 255).astype(np.uint8).tobytes()


if __name__ == '__main__':
    ff = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                           '-i', str(SON), '-map', '0:v', '-map', '1:a', '-af', f'atrim=0:{FIN_MUSIQUE},afade=t=out:st={FIN_MUSIQUE - .2:.2f}:d=0.2,apad',
                           '-c:v', 'libx264', '-crf', '20', '-preset', 'slow', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '192k',
                           '-movflags', '+faststart', '-t', str(FIN), SORTIE], stdin=subprocess.PIPE)
    with Pool(4) as pool:
        for octets in pool.imap(rendu, range(int(FIN * FPS)), chunksize=6):
            ff.stdin.write(octets)
    ff.stdin.close()
    ff.wait()
    print('ok', SORTIE)
