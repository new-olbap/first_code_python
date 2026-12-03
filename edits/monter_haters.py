"""Edit « haters » : copie du mème de la réf. 2 (« *MT haters* » + commentaires, paroles mot par mot, fondus enchaînés,
nuage « fiction » à la fin), version Eris. Instants mesurés sur l'original.

    python3 edits/monter_haters.py sortie.mp4

Médias dans edits/medias/ (non versionné) : edit*.jpg, solo10.jpg (nuage « fiction ») et haters.mp3 (le son de la réf. 2).
Les commentaires sont inventés et anonymes (pas de vrais comptes).
"""
import bisect, math, subprocess, sys
from pathlib import Path
from multiprocessing import Pool
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

MEDIAS = Path(__file__).parent / 'medias'
SON = MEDIAS / 'haters.mp3'
SORTIE = sys.argv[1] if len(sys.argv) > 1 else 'haters.mp4'
T, FPS, FIN = 1080, 30, 7.9
POLICE = '/usr/share/fonts/opentype/inter/Inter-SemiBold.otf'
POLICE_GRAS = '/usr/share/fonts/opentype/inter/Inter-Bold.otf'
POLICE_WM = '/usr/share/fonts/opentype/inter/InterDisplay-ExtraBold.otf'

# (début, image, centre x, y, commentaire de hater ou None)
PLANS = [
    (0.00, 11, .5, .45, ('user8213947', 'eris is literally just violent')),
    (0.63, 2, .5, .45, ('mt_enjoyer', "worst girl and i can't be convinced otherwise")),
    (1.20, 9, .5, .45, ('roxyfan02', 'roxy >>> eris, not even close')),
    (1.70, 17, .5, .3, ('anon_watcher', 'why does everyone like her, she hits rudeus')),
    (2.03, 12, .6, .3, ('user55102', 'overrated character fr')),
    (2.30, 6, .5, .4, ('just_saying', "she's annoying ngl")),
    (2.83, 8, .5, .4, None),
    (3.53, 3, .5, .3, None),
    (4.03, 10, .55, .4, None),   # le livre, pour « literacy »
    (4.87, 13, .45, .2, None),
    (5.63, 16, .5, .3, None),    # elle court : « hop on the bandwagon »
    (6.30, 14, .55, .4, None),
    (6.93, 22, .5, .35, None),
    (7.30, 15, .45, .5, None),   # de dos, avec le nuage « fiction » par-dessus
]
DEBUTS = [p[0] for p in PLANS]
FONDUS = {6.30: .16, 6.93: .13}  # fondus enchaînés (surimpressions de l'original)
TEXTE = [(0, '*Eris haters*'), (2.83, 'Bums'), (3.13, 'Bums dumb'), (3.30, 'Bums dumb as hell'), (3.53, 'They'),
         (3.83, "They don't"), (4.03, "They don't got no"), (4.17, "They don't got no literacy"), (4.33, 'And'),
         (4.50, 'And say'), (4.87, 'They'), (5.17, 'They only hop'), (5.33, 'They only hop on'), (5.50, 'They only hop on the'),
         (5.63, 'They only hop on the bandwagon'), (5.83, 'And'), (6.00, 'And complain'), (6.17, 'And complain about Eris'),
         (6.50, ''), (7.30, '*mediatok slop sticker*')]
TEMPS_TEXTE = [a for a, _ in TEXTE]


def charger(i, fx, fy):
    im = Image.open(MEDIAS / f'edit{i}.jpg').convert('RGB')
    w, h = im.size
    c = min(w, h)
    x0 = min(max(fx * w - c / 2, 0), w - c)
    y0 = min(max(fy * h - c / 2, 0), h - c)
    a = np.asarray(im.resize((T, T), Image.LANCZOS, box=(x0, y0, x0 + c, y0 + c)), np.float32)
    a = a * .88 + 28  # légèrement délavé, comme l'original
    petit = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).resize((270, 270))
    b = np.clip((np.asarray(petit, np.float32) - 175) / 80, 0, 1) * 255
    b = Image.fromarray(b.astype(np.uint8)).filter(ImageFilter.GaussianBlur(10)).resize((T, T), Image.BILINEAR)
    return a + np.asarray(b, np.float32) * .4


IMAGES = [charger(i, fx, fy) for _, i, fx, fy, _ in PLANS]
NUAGE = np.asarray(Image.open(MEDIAS / 'solo10.jpg').convert('RGB').resize((T, T), Image.LANCZOS), np.float32)


def carte_commentaire(pseudo, texte):
    """Commentaire sombre arrondi, avatar gris anonyme."""
    f1, f2, f3 = ImageFont.truetype(POLICE, 26), ImageFont.truetype(POLICE_GRAS, 32), ImageFont.truetype(POLICE, 24)
    w = int(max(f2.getlength(texte), 380)) + 140
    im = Image.new('RGBA', (w, 150), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w - 1, 149), 22, fill=(22, 22, 26, 235))
    d.ellipse((22, 24, 82, 84), fill=(90, 90, 98))
    d.text((100, 22), pseudo, font=f1, fill=(160, 160, 168))
    d.text((100, 56), texte, font=f2, fill=(245, 245, 245))
    d.text((100, 106), 'Reply', font=f3, fill=(140, 140, 148))
    d.text((w - 30, 106), f'{(len(texte) * 37) % 900 + 41}', font=f3, fill=(140, 140, 148), anchor='ra')
    return np.asarray(im, np.float32)


CARTES = [carte_commentaire(*c) if c else None for *_, c in PLANS]
F_TEXTE = ImageFont.truetype(POLICE, 40)


def poser(img, rgba, x, y):
    h, w = rgba.shape[:2]
    a = rgba[..., 3:] / 255
    img[y:y + h, x:x + w] = img[y:y + h, x:x + w] * (1 - a) + rgba[..., :3] * a
    return img


def boite(img, texte, y):
    if not texte: return img
    pil = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(pil)
    w = F_TEXTE.getlength(texte)
    d.rectangle((T / 2 - w / 2 - 12, y - 30, T / 2 + w / 2 + 12, y + 28), fill=(12, 12, 12))
    d.text((T / 2, y), texte, font=F_TEXTE, fill=(255, 255, 255), anchor='mm')
    return np.asarray(pil, np.float32)


def _watermark():
    f = ImageFont.truetype(POLICE_WM, 34)
    m = Image.new('L', (int(f.getlength('@xefixx')) + 40, 70), 0)
    ImageDraw.Draw(m).text((20, 35), '@xefixx', font=f, fill=255, anchor='lm')
    net = np.asarray(m, np.float32) / 255
    ombre = np.asarray(m.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(3)), np.float32) / 255
    return np.dstack([np.repeat(net[..., None] * 255, 3, 2), np.maximum(net * .75, np.clip(ombre * 1.5, 0, 1) * .45) * 255])


WATERMARK = _watermark()


def rendu(n):
    t = n / FPS
    k = bisect.bisect_right(DEBUTS, t) - 1
    debut = DEBUTS[k]
    img = IMAGES[k].copy()
    f = FONDUS.get(debut)
    if f and t < debut + f: img = IMAGES[k - 1] + (img - IMAGES[k - 1]) * ((t - debut) / f)  # surimpression
    if debut == 7.30:  # le nuage se pose sur l'image en mode produit : les lettres foncent l'image
        p = min(1, (t - debut) / .15)
        img = img * (1 - p) + img * (NUAGE / 255) * p
    if CARTES[k] is not None: img = poser(img, CARTES[k], (T - CARTES[k].shape[1]) // 2, int(T * .74))
    img = boite(img, TEXTE[bisect.bisect_right(TEMPS_TEXTE, t) - 1][1], int(T * .5))
    img = poser(img, WATERMARK, T - WATERMARK.shape[1] - 24, 24)
    if t > FIN - .15: img *= max(0, (FIN - t) / .15)
    return np.clip(img, 0, 255).astype(np.uint8).tobytes()


if __name__ == '__main__':
    ff = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{T}x{T}', '-r', str(FPS), '-i', '-',
                           '-i', str(SON), '-map', '0:v', '-map', '1:a', '-af', f'atrim=0:{FIN},afade=t=out:st={FIN - .15:.2f}:d=0.15',
                           '-c:v', 'libx264', '-crf', '19', '-preset', 'slow', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '192k',
                           '-movflags', '+faststart', '-t', str(FIN), SORTIE], stdin=subprocess.PIPE)
    with Pool(4) as pool:
        for octets in pool.imap(rendu, range(int(FIN * FPS)), chunksize=6):
            ff.stdin.write(octets)
    ff.stdin.close()
    ff.wait()
    print('ok', SORTIE)
