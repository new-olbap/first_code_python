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
T, FPS, FIN = 1080, 30, 10.4
FIN_MUSIQUE = 7.9  # après, l'original n'a que l'écran de fin TikTok : on garde la dernière image 2,5 s
POLICE = '/usr/share/fonts/opentype/inter/Inter-SemiBold.otf'
POLICE_GRAS = '/usr/share/fonts/opentype/inter/Inter-Bold.otf'
POLICE_WM = '/usr/share/fonts/opentype/inter/InterDisplay-ExtraBold.otf'

# (début, image, centre x, y, commentaire de hater ou None)
PLANS = [
    (0.00, 11, .5, .45, ('kai.zxn', 'eris is literally just violent 💀', '11-24', '2,481', 37)),
    (0.63, 2, .5, .45, ('user8213947', "worst girl and i can't be convinced otherwise", '11-19', '1,032', 12)),
    (1.20, 9, .5, .45, ('roxy_supremacy', 'roxy >>> eris, not even close', '2d ago', '894', 58)),
    (1.70, 17, .5, .3, ('nightowl.edits', 'why does everyone like her she literally hits rudeus 😭', '11-02', '5,117', 213)),
    (2.03, 12, .6, .3, ('mxrk', 'overrated character fr', '3d ago', '311', 9)),
    (2.30, 6, .5, .4, ('lunaa', "she's so annoying ngl", '10-28', '742', 21)),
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


EMOJI = '/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf'


def coeur(d, cx, cy, r, couleur):
    """Cœur en contour (courbe paramétrique classique)."""
    pts = [(cx + r * 16 * math.sin(a) ** 3 / 16, cy - r * (13 * math.cos(a) - 5 * math.cos(2 * a) - 2 * math.cos(3 * a) - math.cos(4 * a)) / 16)
           for a in np.linspace(0, 2 * math.pi, 80)]
    d.line(pts + [pts[0]], fill=couleur, width=3, joint='curve')


def ecrire(d, im, xy, texte, police, couleur):
    """Texte avec emoji en couleur (police emoji à part)."""
    x, y = xy
    for ch in texte:
        if ord(ch) > 0x2000 and Path(EMOJI).exists():
            e = Image.new('RGBA', (160, 160))
            ImageDraw.Draw(e).text((0, 0), ch, font=ImageFont.truetype(EMOJI, 109), embedded_color=True)
            e = e.crop(e.getbbox()).resize((police.size, police.size), Image.LANCZOS)
            im.alpha_composite(e, (int(x), int(y + police.size * .12)))
            x += police.size + 4
        else:
            d.text((x, y), ch, font=police, fill=couleur)
            x += police.getlength(ch)


def carte_commentaire(pseudo, texte, date, likes, reponses):
    """Commentaire TikTok en mode sombre : avatar, pseudo gris, texte, date + Reply, cœur et likes à droite, « View N replies »."""
    gris = (138, 139, 145)
    f_pseudo, f_texte = ImageFont.truetype(POLICE, 25), ImageFont.truetype('/usr/share/fonts/opentype/inter/Inter-Regular.otf', 30)
    f_petit, f_petit_gras = ImageFont.truetype('/usr/share/fonts/opentype/inter/Inter-Regular.otf', 23), ImageFont.truetype(POLICE, 23)
    w = 760
    # retour à la ligne du commentaire
    lignes, cur = [], ''
    for mot in texte.split():
        essai = (cur + ' ' + mot).strip()
        if f_texte.getlength(essai) > w - 230 and cur: lignes.append(cur); cur = mot
        else: cur = essai
    lignes.append(cur)
    h = 150 + 38 * len(lignes)
    im = Image.new('RGBA', (w, h), (18, 18, 18, 255))
    d = ImageDraw.Draw(im)
    g = np.random.default_rng(len(pseudo) * 7 + reponses)
    c1, c2 = g.integers(60, 230, 3), g.integers(30, 200, 3)
    av = Image.new('RGB', (64, 64))
    av.putdata([tuple(int(c1[k] + (c2[k] - c1[k]) * (y / 63)) for k in range(3)) for y in range(64) for _ in range(64)])
    masque = Image.new('L', (64, 64), 0)
    ImageDraw.Draw(masque).ellipse((0, 0, 63, 63), fill=255)
    im.paste(av, (26, 24), masque)
    d.text((108, 22), pseudo, font=f_pseudo, fill=gris)
    y = 56
    for l in lignes:
        ecrire(d, im, (108, y), l, f_texte, (240, 240, 240))
        y += 38
    d.text((108, y + 10), date, font=f_petit, fill=gris)
    d.text((108 + f_petit.getlength(date) + 30, y + 10), 'Reply', font=f_petit_gras, fill=gris)
    coeur(d, w - 52, 74, 15, gris)
    d.text((w - 52, 96), likes, font=f_petit, fill=gris, anchor='ma')
    y += 58
    d.line((108, y + 14, 140, y + 14), fill=(70, 70, 74), width=2)
    txt = f'View {reponses} replies'
    d.text((152, y), txt, font=f_petit_gras, fill=gris)
    vx = 152 + f_petit_gras.getlength(txt) + 12
    d.line((vx, y + 10, vx + 8, y + 18, vx + 16, y + 10), fill=gris, width=3)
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
    if CARTES[k] is not None: img = poser(img, CARTES[k], (T - CARTES[k].shape[1]) // 2, int(T * .97) - CARTES[k].shape[0])
    img = boite(img, TEXTE[bisect.bisect_right(TEMPS_TEXTE, t) - 1][1], int(T * .5))
    img = poser(img, WATERMARK, T - WATERMARK.shape[1] - 24, 24)
    if t > FIN - .6: img *= max(0, (FIN - t) / .6)
    return np.clip(img, 0, 255).astype(np.uint8).tobytes()


if __name__ == '__main__':
    ff = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{T}x{T}', '-r', str(FPS), '-i', '-',
                           '-i', str(SON), '-map', '0:v', '-map', '1:a', '-af', f'atrim=0:{FIN_MUSIQUE},afade=t=out:st={FIN_MUSIQUE - .15:.2f}:d=0.15,apad',
                           '-c:v', 'libx264', '-crf', '19', '-preset', 'slow', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '192k',
                           '-movflags', '+faststart', '-t', str(FIN), SORTIE], stdin=subprocess.PIPE)
    with Pool(4) as pool:
        for octets in pool.imap(rendu, range(int(FIN * FPS)), chunksize=6):
            ff.stdin.write(octets)
    ff.stdin.close()
    ff.wait()
    print('ok', SORTIE)
