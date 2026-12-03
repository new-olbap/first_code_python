"""Anime une image fixe : les cheveux rouges ondulent comme dans le vent (illusion, pas une vraie animation).

    python3 edits/animer_image.py edit14.jpg sortie.mp4 [durée] [force]

Principe : masque des cheveux par la couleur (rouge/orange saturé), on enlève les petites taches (yeux),
puis on déplace les pixels du masque avec des ondes qui avancent dans le temps.
"""
import math, subprocess, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter

MEDIAS = Path(__file__).parent / 'medias'
T = 1080


def charger(fichier, fx=.5, fy=.4):
    im = Image.open(MEDIAS / fichier).convert('RGB')
    w, h = im.size
    c = min(w, h)
    x0 = min(max(fx * w - c / 2, 0), w - c)
    y0 = min(max(fy * h - c / 2, 0), h - c)
    return np.asarray(im.resize((T, T), Image.LANCZOS, box=(x0, y0, x0 + c, y0 + c)), np.float32)


def masque_cheveux(img):
    """1 sur les cheveux rouges, 0 ailleurs, avec des bords doux."""
    r, g, b = img[..., 0], img[..., 1], img[..., 2]
    # Cheveux : très rouges, peu de vert. La peau, le soleil et le feu ont beaucoup plus de vert.
    rouge = (r > 80) & (g < .5 * r) & (b < .6 * r)
    m = Image.fromarray((rouge * 255).astype(np.uint8)).resize((270, 270))
    m = m.filter(ImageFilter.MinFilter(5)).filter(ImageFilter.MaxFilter(5))  # ouverture : retire les yeux et petites taches
    m = m.filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.GaussianBlur(3))
    return np.asarray(m.resize((T, T), Image.BILINEAR), np.float32) / 255


def flou(m, rayon):
    return np.asarray(Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(rayon)), np.float32) / 255


def morpho(m, filtres):
    """Applique des MinFilter/MaxFilter à un masque 0..1 (travail en 270 px pour aller vite)."""
    im = Image.fromarray((m * 255).astype(np.uint8)).resize((270, 270))
    for fl in filtres: im = im.filter(fl)
    return np.asarray(im.resize((T, T), Image.BILINEAR), np.float32) / 255


def masque_peau(img):
    """Peau claire d'anime : rouge > vert > bleu, mais sans le rouge vif des cheveux."""
    r, g, b = img[..., 0], img[..., 1], img[..., 2]
    peau = (r > 140) & (g > .62 * r) & (g < .97 * r) & (b > .5 * r) & (b < .95 * r) & (r - b > 10)
    return peau.astype(np.float32)


def preparer_vent(img, sens=1.):
    """Calcule une fois ce qui ne dépend pas du temps."""
    m = masque_cheveux(img)
    # Le « cœur » des cheveux (parties épaisses) survit à une érosion ; les mèches fines (pointes, frange) disparaissent.
    coeur = morpho(m, [ImageFilter.MinFilter(9), ImageFilter.MaxFilter(11)])
    pointes = np.clip(m - coeur, 0, 1)
    # Le visage ne bouge jamais : peau + large marge autour (les yeux et la bouche sont dedans).
    protege = flou(morpho(masque_peau(img), [ImageFilter.MinFilter(3), ImageFilter.MaxFilter(15)]), 6)
    ampl = np.clip(flou(pointes, 5) * 2.2, 0, 1) * (1 - np.clip(protege * 1.5, 0, 1))
    yy, xx = np.mgrid[0:T, 0:T].astype(np.float32)
    return dict(img=img, ampl=ampl, xx=xx, yy=yy, sens=sens)


def vent(p, t, force=1.):
    """Image à l'instant t : on lit chaque pixel un peu plus loin, selon des ondes qui avancent."""
    xx, yy, a = p['xx'], p['yy'], p['ampl'] * force
    phase = yy / 95 + xx / 260 - t * 2.6 * p['sens']
    dx = a * (16 * np.sin(phase) + 7 * np.sin(phase * 2.3 + 1.7))
    dy = a * (8 * np.sin(phase * .8 + .9))
    rafale = .75 + .25 * math.sin(t * 1.3)  # le vent forcit et faiblit
    sx = np.clip(xx - dx * rafale, 0, T - 1.001)
    sy = np.clip(yy - dy * rafale, 0, T - 1.001)
    x0, y0 = sx.astype(np.int32), sy.astype(np.int32)
    fx, fy = (sx - x0)[..., None], (sy - y0)[..., None]
    I = p['img']
    haut = I[y0, x0] * (1 - fx) + I[y0, x0 + 1] * fx
    bas = I[y0 + 1, x0] * (1 - fx) + I[y0 + 1, x0 + 1] * fx
    return haut * (1 - fy) + bas * fy


if __name__ == '__main__':
    fichier, sortie = sys.argv[1], sys.argv[2]
    duree = float(sys.argv[3]) if len(sys.argv) > 3 else 3
    force = float(sys.argv[4]) if len(sys.argv) > 4 else 1
    p = preparer_vent(charger(fichier))
    ff = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{T}x{T}', '-r', '30', '-i', '-',
                           '-c:v', 'libx264', '-crf', '20', '-pix_fmt', 'yuv420p', sortie], stdin=subprocess.PIPE)
    for n in range(int(duree * 30)):
        ff.stdin.write(np.clip(vent(p, n / 30, force), 0, 255).astype(np.uint8).tobytes())
    ff.stdin.close()
    ff.wait()
