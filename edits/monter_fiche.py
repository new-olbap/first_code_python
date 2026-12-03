"""Edit « fiche » : dossier de personnage façon jeu vidéo. Écriture machine, chargement, puis sur le drop la fiche
d'Eris apparaît ; les stats se remplissent sur chaque kick, la photo change à chaque kick, et le rang tombe à la fin.

    python3 edits/monter_fiche.py sortie.mp4

Médias dans edits/medias/ (non versionné) : edit*.jpg et musique.mp3 (son de la réf. 7).
"""
import bisect, math, subprocess, sys
from pathlib import Path
from multiprocessing import Pool
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

MEDIAS = Path(__file__).parent / 'medias'
SON = MEDIAS / 'musique.mp3'
SORTIE = sys.argv[1] if len(sys.argv) > 1 else 'fiche.mp4'
T, FPS, FIN = 1080, 30, 15.0
MONO = '/usr/share/fonts/truetype/jetbrains-mono/JetBrainsMono-Bold.ttf'
NOIR = '/usr/share/fonts/opentype/inter/InterDisplay-Black.otf'
ROUGE, GRIS, BLANC, FOND = (235, 52, 64), (130, 130, 140), (240, 240, 240), (12, 12, 16)

DROP = 4.23
KICKS = [4.88, 5.48, 6.08, 6.73, 7.34, 7.99, 8.59, 9.24, 9.89, 10.5, 11.1, 11.75, 12.35, 13.0]
STATS = [('STRENGTH', 96), ('SPEED', 93), ('SWORDSMANSHIP', 98), ('INSTINCT', 99), ('PATIENCE', 8), ('LOYALTY', 100)]
TRAITS = ['> Sword God Style', '> Fearless in battle', '> Never backs down']
RANG = 12.35

# Photos (fichier, centre x, y), une nouvelle à chaque kick
PHOTOS = [(4, .5, .4), (9, .5, .4), (16, .5, .3), (12, .6, .3), (6, .5, .4), (7, .5, .45), (8, .5, .4), (2, .5, .45),
          (11, .5, .45), (10, .55, .38), (13, .45, .2), (5, .4, .45), (17, .5, .3), (19, .6, .35), (14, .55, .4)]
PW, PH, PX, PY = 420, 560, 60, 150


def photo(i, fx, fy):
    im = Image.open(MEDIAS / f'edit{i}.jpg').convert('RGB')
    w, h = im.size
    k = max(PW / w, PH / h)
    cw, ch = PW / k, PH / k
    x0 = min(max(fx * w - cw / 2, 0), w - cw)
    y0 = min(max(fy * h - ch / 2, 0), h - ch)
    return im.resize((PW, PH), Image.LANCZOS, box=(x0, y0, x0 + cw, y0 + ch))


IMGS = [photo(*p) for p in PHOTOS]
GRIS_IMG = IMGS[0].convert('L').convert('RGB')

F = {n: ImageFont.truetype(MONO, n) for n in (24, 28, 32, 40)}
F_NOM = ImageFont.truetype(NOIR, 120)
F_RANG = ImageFont.truetype(NOIR, 330)

_yy = np.arange(T)[:, None, None]
SCAN = np.where(_yy % 4 < 2, 1.0, .9).astype(np.float32)  # lignes d'écran
_d = np.hypot(*(np.mgrid[0:T, 0:T] - T / 2.)) / (T * .72)
VIGNETTE = np.clip(1 - .5 * _d ** 2, 0, 1)[..., None].astype(np.float32)


def lisse(x):
    x = min(1, max(0, x))
    return x * x * (3 - 2 * x)


def machine(d, xy, texte, t0, t, police, couleur, vitesse=22):
    """Texte qui s'écrit lettre par lettre, avec un curseur."""
    n = int((t - t0) * vitesse)
    if n < 0: return
    s = texte[:n]
    curseur = '_' if n <= len(texte) and int(t * 4) % 2 == 0 else ''
    d.text(xy, s + curseur, font=police, fill=couleur)


def coins(d, x0, y0, x1, y1, l=34, c=ROUGE):
    for (x, y, sx, sy) in ((x0, y0, 1, 1), (x1, y0, -1, 1), (x0, y1, 1, -1), (x1, y1, -1, -1)):
        d.line((x, y, x + sx * l, y), fill=c, width=5)
        d.line((x, y, x, y + sy * l), fill=c, width=5)


def rendu(n):
    t = n / FPS
    im = Image.new('RGB', (T, T), FOND)
    d = ImageDraw.Draw(im)
    rgb_decalage = 0

    if t < 2.32:  # écran noir, écriture machine
        machine(d, (120, 470), 'ACCESSING FILE...', .46, t, F[40], GRIS)
        machine(d, (120, 540), 'SUBJECT: ERIS BOREAS GREYRAT', 1.39, t, F[40], BLANC, 30)
    elif t < DROP:  # chargement : la photo grésille en noir et blanc, barre qui se remplit
        p = (t - 2.32) / (DROP - 2.32)
        if int(t * 15) % 3: im.paste(GRIS_IMG, (330, 160))
        coins(d, 330, 160, 330 + PW, 160 + PH)
        d.text((T / 2, 790), f'LOADING DATA  {int(p * 100):3d}%', font=F[32], fill=GRIS, anchor='mm')
        d.rectangle((240, 830, 840, 846), outline=GRIS, width=2)
        d.rectangle((243, 833, 243 + int(594 * p), 843), fill=ROUGE)
        rgb_decalage = int(10 * p * p * (int(t * 20) % 2))
    else:  # la fiche
        k = bisect.bisect_right(KICKS, t)
        im.paste(IMGS[k % len(IMGS)], (PX, PY))
        coins(d, PX, PY, PX + PW, PY + PH)
        d.text((60, 70), 'FILE #0347', font=F[28], fill=ROUGE)
        d.text((T - 60, 70), 'STATUS: ALIVE', font=F[28], fill=GRIS, anchor='ra')
        d.text((530, 140), 'ERIS', font=F_NOM, fill=BLANC)
        d.text((534, 285), 'BOREAS GREYRAT', font=F[32], fill=GRIS)
        d.text((534, 330), 'CLASS: SWORD KING', font=F[32], fill=ROUGE)
        for j, (nom, val) in enumerate(STATS):  # une stat par kick
            y = 410 + j * 52
            d.text((534, y), nom, font=F[24], fill=GRIS)
            t0 = KICKS[j]
            if t < t0: continue
            p = lisse((t - t0) / .3)
            v = int(val * p)
            d.rectangle((534, y + 32, 534 + 380, y + 40), fill=(40, 40, 48))
            d.rectangle((534, y + 32, 534 + int(380 * v / 100), y + 40), fill=ROUGE if val < 50 or val == 100 else BLANC)
            d.text((T - 60, y), f'{v}', font=F[24], fill=BLANC, anchor='ra')
        d.text((60, 750), 'TRAITS', font=F[28], fill=ROUGE)
        for j, tr in enumerate(TRAITS):
            machine(d, (60, 800 + j * 48), tr, KICKS[6 + j], t, F[28], BLANC, 40)
        if t >= KICKS[9]:
            d.text((60, 960), 'WEAKNESS:', font=F[28], fill=ROUGE)
            machine(d, (240, 960), 'Rudeus.', KICKS[10], t, F[28], BLANC, 18)
        if t >= KICKS[11]: d.text((800, 760), 'RANK', font=F[28], fill=GRIS, anchor='mm')
        if t >= RANG:  # le rang tombe comme un tampon
            p = lisse((t - RANG) / .12)
            tampon = Image.new('RGBA', (420, 420))
            ImageDraw.Draw(tampon).text((210, 210), 'S', font=F_RANG, fill=ROUGE + (255,), anchor='mm')
            tampon = tampon.rotate(-8, Image.BICUBIC)
            s = int(420 * (1.8 - .8 * p))
            tampon = tampon.resize((s, s), Image.BICUBIC)
            im.paste(tampon, (800 - s // 2, 900 - s // 2), tampon)
        if DROP <= t < DROP + .15: rgb_decalage = 14
        if any(0 <= t - c < .07 for c in KICKS): rgb_decalage = 6

    a = np.asarray(im, np.float32)
    if rgb_decalage:
        a[..., 0] = np.roll(a[..., 0], rgb_decalage, 1)
        a[..., 2] = np.roll(a[..., 2], -rgb_decalage, 1)
    if t >= DROP: a += (255 - a) * .85 * math.exp(-(t - DROP) / .1)  # flash du drop
    if t >= RANG: a += (255 - a) * .5 * math.exp(-(t - RANG) / .08)
    a = a * SCAN * VIGNETTE
    d2 = ImageDraw.Draw(img := Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)))
    d2.text((T - 24, T - 24), '@xefixx', font=F[24], fill=(150, 150, 160), anchor='rd')
    a = np.asarray(img, np.float32)
    if t > FIN - .5: a *= max(0, (FIN - t) / .5)
    return np.clip(a, 0, 255).astype(np.uint8).tobytes()


if __name__ == '__main__':
    ff = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{T}x{T}', '-r', str(FPS), '-i', '-',
                           '-i', str(SON), '-map', '0:v', '-map', '1:a', '-af', f'atrim=0:{FIN},afade=t=out:st={FIN - .8:.2f}:d=0.8',
                           '-c:v', 'libx264', '-crf', '19', '-preset', 'slow', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '192k',
                           '-movflags', '+faststart', '-t', str(FIN), SORTIE], stdin=subprocess.PIPE)
    with Pool(4) as pool:
        for octets in pool.imap(rendu, range(int(FIN * FPS)), chunksize=6):
            ff.stdin.write(octets)
    ff.stdin.close()
    ff.wait()
    print('ok', SORTIE)
