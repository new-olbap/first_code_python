"""Edit « BD » : copie du style de la réf. 6 (planches noir et blanc très contrastées, alternance sombre / très clair,
une seule image qui passe en rouge et bleu nuit, fin au noir), avec Eris. Instants mesurés sur l'original.

    python3 edits/monter_bd.py sortie.mp4

Médias dans edits/medias/ (non versionné) : edit*.jpg et bd.mp3 (le son de la réf. 6).
"""
import bisect, math, subprocess, sys
from pathlib import Path
from multiprocessing import Pool
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

MEDIAS = Path(__file__).parent / 'medias'
SON = MEDIAS / 'bd.mp3'
SORTIE = sys.argv[1] if len(sys.argv) > 1 else 'bd.mp4'
T, FPS, FIN = 1080, 30, 12.1
NOIR = 11.97  # écran noir final, comme l'original

# (début, image, centre x, y, zoom, rendu) — rendu : 'sombre' (noirs écrasés) ou 'clair' (planche très blanche)
PLANS = [
    (0.00, 4, .5, .4, 1.0, 'sombre'),   # épée devant les yeux
    (2.13, 3, .5, .35, 1.0, 'sombre'),  # plan large, en pied
    (3.33, 18, .4, .3, 1.0, 'clair'),   # croquis blanc
    (4.13, 12, .6, .35, 1.0, 'sombre'), # combat
    (5.13, 15, .45, .45, 1.0, 'clair'), # de dos dans les éclairs
    (6.07, 7, .5, .45, 1.2, 'sombre'),  # gros plan visage
    (7.13, 19, .6, .4, 1.0, 'sombre'),  # boule de feu…
    (8.13, 19, .6, .4, 1.0, 'rouge'),   # …la même image en rouge et bleu nuit
    (9.07, 16, .5, .3, 1.0, 'sombre'),  # course
    (10.00, 10, .55, .38, 1.0, 'sombre'),  # sort du noir
    (10.93, 14, .55, .4, 1.0, 'sombre'),   # coucher de soleil, dernière image
]
DEBUTS = [p[0] for p in PLANS]


def preparer(i, fx, fy, zoom, rendu_):
    im = Image.open(MEDIAS / f'edit{i}.jpg').convert('RGB')
    w, h = im.size
    c = min(w, h) / zoom
    x0 = min(max(fx * w - c / 2, 0), w - c)
    y0 = min(max(fy * h - c / 2, 0), h - c)
    g = np.asarray(im.resize((T, T), Image.LANCZOS, box=(x0, y0, x0 + c, y0 + c)).convert('L'), np.float32)
    g = np.asarray(Image.fromarray(g.astype(np.uint8)).filter(ImageFilter.UnsharpMask(3, 140, 2)), np.float32)
    # Contraste de BD : on étire entre deux percentiles ; « clair » garde surtout les traits sur du blanc
    lo, hi = np.percentile(g, (35, 97)) if rendu_ != 'clair' else np.percentile(g, (3, 55))
    g = np.clip((g - lo) / max(hi - lo, 1), 0, 1)
    g = g ** (1.15 if rendu_ != 'clair' else .8)
    if rendu_ == 'rouge':  # bichromie : noir → bleu nuit, blanc → rouge
        return np.array([22, 24, 70], np.float32) * (1 - g[..., None]) + np.array([238, 72, 92], np.float32) * g[..., None]
    return np.repeat(g[..., None] * 245 + 6, 3, 2)


IMAGES = [preparer(i, fx, fy, z, r) for _, i, fx, fy, z, r in PLANS]

_yy, _xx = np.mgrid[0:T, 0:T].astype(np.float32)
VIGNETTE = np.clip(1 - .35 * (((_xx - T / 2) ** 2 + (_yy - T / 2) ** 2) / (T * T / 2)) ** 1.5, 0, 1)[..., None]


def trainee(img, px):
    """Flou de mouvement horizontal (le « coup » de caméra de l'original vers 1,5 s)."""
    return sum(np.roll(img, int(px * j / 6), axis=1) for j in range(7)) / 7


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
    if t >= NOIR:
        img = np.zeros((T, T, 3), np.float32)
    else:
        k = bisect.bisect_right(DEBUTS, t) - 1
        u = t - DEBUTS[k]
        img = IMAGES[k].copy()
        if 1.4 <= t < 1.85:  # coup de caméra avec traînée et surexposition
            p = math.sin((t - 1.4) / .45 * math.pi)
            img = trainee(img, 90 * p) * (1 - .35 * p) + 255 * .35 * p
        if DEBUTS[k] == 8.13 and t > 8.95: img *= max(.35, 1 - (t - 8.95) / .12 * .65)  # la bichromie s'assombrit
        if DEBUTS[k] == 10.00: img *= min(1, u / .3)  # sort du noir
        img *= .97 + .03 * math.sin(t * 47)  # léger scintillement de projecteur
        img = img * VIGNETTE
        img += np.random.default_rng(n).normal(0, 7, (T, T, 1)).astype(np.float32)  # grain de papier
    h, w = WM_NET.shape
    a = WM_ALPHA[..., None]
    img[24:24 + h, T - w - 24:T - 24] = img[24:24 + h, T - w - 24:T - 24] * (1 - a) + WM_NET[..., None] * 255 * a
    return np.clip(img, 0, 255).astype(np.uint8).tobytes()


if __name__ == '__main__':
    ff = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{T}x{T}', '-r', str(FPS), '-i', '-',
                           '-i', str(SON), '-map', '0:v', '-map', '1:a', '-af', f'atrim=0:{FIN},afade=t=out:st={FIN - .2:.2f}:d=0.2',
                           '-c:v', 'libx264', '-crf', '19', '-preset', 'slow', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '192k',
                           '-movflags', '+faststart', '-t', str(FIN), SORTIE], stdin=subprocess.PIPE)
    with Pool(4) as pool:
        for octets in pool.imap(rendu, range(int(FIN * FPS)), chunksize=6):
            ff.stdin.write(octets)
    ff.stdin.close()
    ff.wait()
    print('ok', SORTIE)
