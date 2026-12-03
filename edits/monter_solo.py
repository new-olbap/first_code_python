"""Edit « solo » : copie du style de la réf. 1 (images très lumineuses, sous-titres mot par mot dans une boîte noire,
compteur -1 … -15 où chaque image sort du blanc), avec Eris. Instants mesurés sur l'original.

    python3 edits/monter_solo.py sortie.mp4

Médias dans edits/medias/ (non versionné) : edit1.jpg … edit24.jpg, solo1.jpg … solo14.jpg et solo.mp3 (le son de la réf. 1).
"""
import bisect, math, subprocess, sys
from pathlib import Path
from multiprocessing import Pool
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

MEDIAS = Path(__file__).parent / 'medias'
SON = MEDIAS / 'solo.mp3'
SORTIE = sys.argv[1] if len(sys.argv) > 1 else 'solo.mp4'
T, FPS, FIN = 1080, 30, 19.0
POLICE = '/usr/share/fonts/opentype/inter/Inter-SemiBold.otf'
POLICE_WM = '/usr/share/fonts/opentype/inter/InterDisplay-ExtraBold.otf'

# Centre du visage (x, y) de chaque image
CENTRES = {1: (.5, .3), 2: (.5, .45), 4: (.5, .4), 5: (.4, .45), 6: (.5, .4), 7: (.5, .45), 8: (.5, .4), 9: (.5, .45),
           10: (.55, .38), 11: (.5, .45), 12: (.6, .25), 13: (.45, .2), 14: (.55, .4), 15: (.45, .5), 16: (.5, .3),
           17: (.5, .3), 18: (.4, .3), 19: (.6, .35), 22: (.5, .35), 24: (.5, .3), 'solo10.jpg': (.45, .47)}

# ---------- Plans : (début, image, zoom du cadrage, sous-titres [(instant, texte)] ou numéro du compteur) ----------
PAROLES = [
    (0.00, 14, 1.0, [(0.13, 'she'), (0.53, 'she says'), (0.97, 'she says i')]),
    (1.13, 'solo10.jpg', 1.6, [(1.13, 'she says i solo'), (1.70, 'she says i solo fiction')]),
    (3.10, 16, 1.0, [(3.10, 'and'), (3.63, 'and i'), (3.90, 'and i know'), (4.13, 'and i know i'), (4.33, 'and i know i do'),
                     (4.53, 'and i know i dooo'), (4.73, 'and i know i dooooo'), (4.97, 'and i know i doooooooo')]),
    (8.60, 24, 1.5, [(8.60, "i don't like me either")]),
    (13.63, 13, 1.0, [(13.63, "i don't like me either")]),
    (14.63, 18, 1.0, [(14.63, "i don't like me either")]),  # croquis aux tons blancs
]
COMPTEUR = [5.30, 6.00, 6.67, 7.27, 7.93, 10.50, 11.07, 11.77, 12.50, 13.20, 15.80, 16.30, 16.97, 17.57, 18.17]
IMAGES_COMPTEUR = [f'solo{n}.jpg' for n in (1, 2, 3, 4, 5, 6, 7, 8, 9, 11, 12, 13, 14)] + [22, 15]  # 13 personnages, puis Eris
PLANS = sorted([(t, 'paroles', i, z, s) for t, i, z, s in PAROLES] +
               [(t, 'compteur', i, 1.0, n + 1) for n, (t, i) in enumerate(zip(COMPTEUR, IMAGES_COMPTEUR))])
DEBUTS = [p[0] for p in PLANS]


# ---------- Rendu des images : très lumineux, blancs qui bavent (comme l'original) ----------
def charger(i, zoom):
    im = Image.open(MEDIAS / (i if isinstance(i, str) else f'edit{i}.jpg')).convert('RGB')
    fx, fy = CENTRES.get(i, (.5, .4))
    w, h = im.size
    c = min(w, h) / zoom
    x0 = min(max(fx * w - c / 2, 0), w - c)
    y0 = min(max(fy * h - c / 2, 0), h - c)
    a = np.asarray(im.resize((T, T), Image.LANCZOS, box=(x0, y0, x0 + c, y0 + c)), np.float32)
    if i == 'solo10.jpg': return np.clip((a - 128) * 1.15 + 120, 0, 255)  # nuage de mots : net et plus sombre, pas délavé
    a = a * .82 + 46  # noirs relevés, image délavée
    lum = a.mean(2, keepdims=True)
    a = lum + (a - lum) * 1.15
    petit = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).resize((270, 270))
    b = np.clip((np.asarray(petit, np.float32) - 170) / 85, 0, 1) * 255
    b = Image.fromarray(b.astype(np.uint8)).filter(ImageFilter.GaussianBlur(10)).resize((T, T), Image.BILINEAR)
    return a + np.asarray(b, np.float32) * .55  # lueur des zones claires


# Éclairage : lumière chaude qui entre par le coin haut gauche, avec quelques rayons (fixe, pas de balayage).
_yy, _xx = np.mgrid[0:T, 0:T].astype(np.float32)
_d = np.hypot(_xx + T * .05, _yy + T * .08) / T
_a = np.arctan2(_yy + T * .08, _xx + T * .05)
_rayons = (.5 + .5 * np.sin(_a * 26)) ** 4 * np.clip(1 - _d / 1.1, 0, 1)
LUMIERE = np.clip((np.exp(-_d / .38) * .85 + _rayons * .3)[..., None] * np.array([255, 214, 160], np.float32), 0, 255)


def eclairage(img):
    return 255 - (255 - img) * (255 - LUMIERE) / 255  # mode « superposition lumière »


CACHE = {}


def image(i, zoom):
    if (i, zoom) not in CACHE: CACHE[i, zoom] = charger(i, zoom)
    return CACHE[i, zoom]


def flou_radial(img, force):
    """Flou de vitesse vers le centre."""
    if force < .01: return img
    pil, acc = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)), img.copy()
    for j in range(1, 6):
        c = T / (1 + force * j / 5)
        o = (T - c) / 2
        acc += np.asarray(pil.resize((T, T), Image.BILINEAR, box=(o, o, o + c, o + c)), np.float32)
    return acc / 6


# ---------- Texte ----------
F_SOUS_TITRE = ImageFont.truetype(POLICE, 40)


def boite(img, texte, y):
    """Texte blanc dans une boîte noire, centré (sous-titres et compteur)."""
    pil = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(pil)
    w = F_SOUS_TITRE.getlength(texte)
    d.rectangle((T / 2 - w / 2 - 12, y - 30, T / 2 + w / 2 + 12, y + 28), fill=(12, 12, 12))
    d.text((T / 2, y), texte, font=F_SOUS_TITRE, fill=(255, 255, 255), anchor='mm')
    return np.asarray(pil, np.float32)


def _watermark():
    f = ImageFont.truetype(POLICE_WM, 34)
    m = Image.new('L', (int(f.getlength('@xefixx')) + 40, 70), 0)
    ImageDraw.Draw(m).text((20, 35), '@xefixx', font=f, fill=255, anchor='lm')
    net = np.asarray(m, np.float32) / 255
    ombre = np.asarray(m.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(3)), np.float32) / 255
    return net, np.maximum(net * .75, np.clip(ombre * 1.5, 0, 1) * .45)


WM_NET, WM_ALPHA = _watermark()


def watermark(img):
    h, w = WM_NET.shape
    x, y = T - w - 24, 24
    a = WM_ALPHA[..., None]
    img[y:y + h, x:x + w] = img[y:y + h, x:x + w] * (1 - a) + (WM_NET[..., None] * 255) * a
    return img


# ---------- Une image de la vidéo ----------
def rendu(n):
    t = n / FPS
    k = bisect.bisect_right(DEBUTS, t) - 1
    debut, genre, i, zoom, info = PLANS[k]
    u = t - debut
    img = image(i, zoom).copy()
    if genre == 'paroles':
        img = flou_radial(img, .35 * math.exp(-u / .1))  # flou seulement à l'entrée
        if debut < 5.3: img = eclairage(img)  # les premières photos
        txt = [s for ts, s in info if ts <= t]
        if txt: img = boite(img, txt[-1], T // 2)
    else:
        # L'image sort du blanc, avec un léger flou radial qui se dissipe
        p = min(1, u / .4)
        e = p * p * (3 - 2 * p)
        img = flou_radial(img, .25 * (1 - e))
        img = 255 - (255 - img) * e
        img = boite(img, f'-{info}', T // 2)
    img = watermark(img)
    if t > FIN - .3: img = 255 - (255 - img) * max(0, (FIN - t) / .3)  # finit dans le blanc, comme l'original
    return np.clip(img, 0, 255).astype(np.uint8).tobytes()


if __name__ == '__main__':
    ff = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{T}x{T}', '-r', str(FPS), '-i', '-',
                           '-i', str(SON), '-map', '0:v', '-map', '1:a', '-af', f'atrim=0:{FIN},afade=t=out:st={FIN - .3:.2f}:d=0.3',
                           '-c:v', 'libx264', '-crf', '19', '-preset', 'slow', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '192k',
                           '-movflags', '+faststart', '-t', str(FIN), SORTIE], stdin=subprocess.PIPE)
    with Pool(4) as pool:
        for octets in pool.imap(rendu, range(int(FIN * FPS)), chunksize=6):
            ff.stdin.write(octets)
    ff.stdin.close()
    ff.wait()
    print('ok', SORTIE)
