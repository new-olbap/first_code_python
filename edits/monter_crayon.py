"""Edit « crayon » : copie du style de la réf. 5 (volets qui glissent, panoramique vers les pieds, titre gribouillé qui
clignote), avec Eris en couleur sur une texture de papier. Instants mesurés sur l'original.

    python3 edits/monter_crayon.py sortie.mp4

Médias dans edits/medias/ (non versionné) : edit*.jpg et crayon.mp3 (le son de la réf. 5).
"""
import bisect, math, subprocess, sys
from pathlib import Path
from multiprocessing import Pool
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

MEDIAS = Path(__file__).parent / 'medias'
SON = MEDIAS / 'crayon.mp3'
SORTIE = sys.argv[1] if len(sys.argv) > 1 else 'crayon.mp4'
T, FPS = 1080, 30
FIN_MUSIQUE, FIN = 8.0, 9.0  # la dernière image reste 1 s de plus
POLICE = '/usr/share/fonts/opentype/inter/InterDisplay-Black.otf'


# ---------- Texture de papier ----------
def papier():
    g = np.random.default_rng(5)
    grain = np.asarray(Image.fromarray((g.random((T // 3, T // 3)) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.2))
                       .resize((T, T), Image.BICUBIC), np.float32) / 255
    fibres = np.asarray(Image.fromarray((g.random((T, T // 8)) * 255).astype(np.uint8)).resize((T, T), Image.BILINEAR)
                        .filter(ImageFilter.GaussianBlur(2)), np.float32) / 255
    return (.9 + .07 * grain + .03 * fibres)[..., None]


PAPIER = papier()


def charger(i):
    im = Image.open(MEDIAS / f'edit{i}.jpg').convert('RGB')
    if min(im.size) < 1600:
        k = 1600 / min(im.size)
        im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
    a = np.asarray(im.filter(ImageFilter.UnsharpMask(2, 90, 2)), np.float32)
    lum = a.mean(2, keepdims=True)
    a = lum + (a - lum) * .8  # couleurs un peu adoucies, comme un dessin
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


SOURCES = {i: charger(i) for i in (3, 9, 10, 5, 16, 4)}


def cadre(i, zoom, fx, fy):
    im = SOURCES[i]
    w, h = im.size
    c = min(w, h) / zoom
    x0 = min(max(fx * w - c / 2, 0), w - c)
    y0 = min(max(fy * h - c / 2, 0), h - c)
    return np.asarray(im.resize((T, T), Image.BILINEAR, box=(x0, y0, x0 + c, y0 + c)), np.float32) * PAPIER


def lisse(x):
    x = min(1, max(0, x))
    return x * x * (3 - 2 * x)


# ---------- Plans (fonction du temps) ----------
def plan(t):
    if t < 1.2: return cadre(3, 1.0 + .05 * t / 1.2, .5, .35)       # en pied, très lente avancée
    if t < 2.2: return cadre(9, 1.1, .5, .4 + .03 * (t - 1.2))      # gros plan visage
    if t < 3.2: return cadre(10, 1.05, .55, .38)                     # yeux fermés dans la lumière
    if t < 4.2: return cadre(5, 1.15, .45, .4)                       # visage, yeux fermés
    if t < 6.2:                                                     # elle court, puis la caméra descend vers ses pieds
        p = lisse((t - 4.8) / .3)
        return cadre(16, 1.0 + .7 * p, .5 + .15 * p, .3 + .48 * p + .02 * max(0, t - 5.1))
    return cadre(4, 1.2, .5, .4)                                     # l'épée devant les yeux


VOLETS = [(1.8, .4, 'droite'), (3.8, .4, 'droite'), (5.8, .4, 'bas')]  # l'image suivante glisse par-dessus


def avec_volet(t):
    for debut, duree, sens in VOLETS:
        if debut <= t < debut + duree:
            p = lisse((t - debut) / duree)
            avant, apres = plan(debut - .01), plan(debut + duree + .01)
            img = avant.copy()
            if sens == 'droite':
                x = int(T * (1 - p))
                img[:, x:] = apres[:, x:]
            else:
                y = int(T * (1 - p))
                img[y:] = apres[y:]
            return img
    return plan(t)


# ---------- Titre gribouillé ----------
def _titre():
    f = ImageFont.truetype(POLICE, 300)
    m = Image.new('L', (T, 420), 0)
    ImageDraw.Draw(m).text((T / 2, 210), 'ERIS', font=f, fill=255, anchor='mm')
    contour = m.filter(ImageFilter.FIND_EDGES).filter(ImageFilter.MaxFilter(3))
    return contour


TITRE = _titre()


def gribouillis(img, t, n):
    """Trois tracés du contour, décalés au hasard à chaque image : effet griffonné qui tremble."""
    if not 4.2 <= t < 4.75: return img
    if int(t * 30) % 5 == 3: return img  # clignote
    g = np.random.default_rng(n)
    acc = np.zeros((420, T), np.float32)
    for _ in range(5):
        dx, dy = g.integers(-14, 15, 2)
        acc = np.maximum(acc, np.roll(np.asarray(TITRE, np.float32), (dy, dx), (0, 1)))
    a = acc[..., None] / 255 * .95
    y0 = int(T * .42)
    img[y0:y0 + 420] = img[y0:y0 + 420] * (1 - a) + 250 * a
    return img


def _watermark():
    f = ImageFont.truetype('/usr/share/fonts/opentype/inter/InterDisplay-ExtraBold.otf', 34)
    m = Image.new('L', (int(f.getlength('@xefixx')) + 40, 70), 0)
    ImageDraw.Draw(m).text((20, 35), '@xefixx', font=f, fill=255, anchor='lm')
    net = np.asarray(m, np.float32) / 255
    ombre = np.asarray(m.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(3)), np.float32) / 255
    return net, np.maximum(net * .75, np.clip(ombre * 1.5, 0, 1) * .45)


WM_NET, WM_ALPHA = _watermark()


def rendu(n):
    t = n / FPS
    img = gribouillis(avec_volet(t), t, n)
    h, w = WM_NET.shape
    a = WM_ALPHA[..., None]
    img[24:24 + h, T - w - 24:T - 24] = img[24:24 + h, T - w - 24:T - 24] * (1 - a) + WM_NET[..., None] * 255 * a
    if t > FIN - .5: img *= max(0, (FIN - t) / .5)
    return np.clip(img, 0, 255).astype(np.uint8).tobytes()


if __name__ == '__main__':
    ff = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{T}x{T}', '-r', str(FPS), '-i', '-',
                           '-i', str(SON), '-map', '0:v', '-map', '1:a', '-af', f'atrim=0:{FIN_MUSIQUE},afade=t=out:st={FIN_MUSIQUE - .2:.2f}:d=0.2,apad',
                           '-c:v', 'libx264', '-crf', '19', '-preset', 'slow', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '192k',
                           '-movflags', '+faststart', '-t', str(FIN), SORTIE], stdin=subprocess.PIPE)
    with Pool(4) as pool:
        for octets in pool.imap(rendu, range(int(FIN * FPS)), chunksize=6):
            ff.stdin.write(octets)
    ff.stdin.close()
    ff.wait()
    print('ok', SORTIE)
