"""Edit « mix » : enchaîne les passages des edits qui ont plu — photos empilées + ERIS qui se construit (typo),
citations serif sur images lumineuses, liste qui défile, dictionnaire, carton noir (biographie). Musique de la réf. 7.

    python3 edits/monter_mix.py sortie.mp4

Médias dans edits/medias/ (non versionné) : edit1.jpg … edit23.jpg et musique.mp3.
"""
import bisect, math, subprocess, sys
from pathlib import Path
from multiprocessing import Pool
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

MEDIAS = Path(__file__).parent / 'medias'
SON = MEDIAS / 'musique.mp3'
SORTIE = sys.argv[1] if len(sys.argv) > 1 else 'mix.mp4'
T, FPS, FIN = 1080, 30, 16.5
NOIR_P = '/usr/share/fonts/opentype/inter/InterDisplay-Black.otf'
SERIF = '/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf'
SERIF_IT = '/usr/share/fonts/truetype/liberation/LiberationSerif-Italic.ttf'
SERIF_GRAS = '/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf'
SANS = '/usr/share/fonts/opentype/inter/InterDisplay-ExtraBold.otf'

KICKS = [0.46, 0.93, 1.39, 2.32, 2.83, 3.44, 4.23, 4.88, 5.48, 6.08, 6.73, 7.34, 7.99, 8.59, 9.24, 9.89, 10.5, 11.1,
         11.75, 12.35, 13.0, 14.26]
PILE, LETTRES, DROP, LISTE_T, DICO_T, CARTON = 0, 2.32, 4.23, 8.59, 13.0, 14.26

C = {1: (.5, .3), 2: (.5, .45), 3: (.5, .2), 4: (.5, .4), 5: (.4, .45), 6: (.5, .4), 7: (.5, .45), 8: (.5, .4), 9: (.5, .45),
     10: (.55, .38), 11: (.5, .45), 12: (.6, .25), 13: (.45, .2), 14: (.55, .4), 15: (.45, .45), 16: (.5, .3), 17: (.5, .3),
     18: (.4, .3), 19: (.6, .35), 20: (.5, .22), 21: (.5, .35), 22: (.5, .35), 23: (.45, .25)}
SOURCES = {i: Image.open(MEDIAS / f'edit{i}.jpg').convert('RGB') for i in C}


def recadre(i, w, h):
    im, (fx, fy) = SOURCES[i], C[i]
    iw, ih = im.size
    k = max(w / iw, h / ih)
    cw, ch = w / k, h / k
    x0 = min(max(fx * iw - cw / 2, 0), iw - cw)
    y0 = min(max(fy * ih - ch / 2, 0), ih - ch)
    return im.resize((w, h), Image.LANCZOS, box=(x0, y0, x0 + cw, y0 + ch))


# ---------- 1. Photos empilées sur fond gris, noir et blanc sauf le rouge (typo) ----------
_yy, _xx = np.mgrid[0:T, 0:T].astype(np.float32)
FOND_GRIS = np.repeat(np.clip(238 - 40 * (np.hypot(_xx - T / 2, _yy - T / 2) / (T / 2)) ** 2, 0, 255)[..., None], 3, 2)


def nb_sauf_rouge(im):
    a = np.asarray(im, np.float32)
    g = np.clip(((a @ np.array([.299, .587, .114], np.float32))[..., None] - 128) * 1.35 + 128, 0, 255)
    r = np.clip((a[..., :1] - np.maximum(a[..., 1:2], a[..., 2:3]) - 50) / 70, 0, 1)
    return g * (1 - r) + g * np.array([1.05, .28, .25], np.float32) * r + np.array([30, 0, 0], np.float32) * r


PILE_T = [0, .46, .93, 1.39, 1.85]
PILE_IMG = [3, 19, 12, 16, 13]
PILE_PLACE = [(560, 780, -150, -20), (800, 640, 40, 30), (520, 760, 170, -40), (760, 700, -60, 60), (600, 820, 60, -10)]
PILE_CARTES = [nb_sauf_rouge(recadre(i, w, h)) for i, (w, h, _, _) in zip(PILE_IMG, PILE_PLACE)]


def pile(t):
    img = FOND_GRIS.copy()
    for j, t0 in enumerate(PILE_T):
        if t < t0: break
        w, h, dx, dy = PILE_PLACE[j]
        x, y = T // 2 - w // 2 + dx, T // 2 - h // 2 + dy
        img[y:y + h, x:x + w] = PILE_CARTES[j]
    return img


# ---------- 2. ERIS qui se construit lettre par lettre (typo) ----------
def lettres(texte, h):
    f = ImageFont.truetype(NOIR_P, int(h * 1.37))
    m = Image.new('L', (int(f.getlength(texte)) + 40, int(h * 1.6)), 0)
    ImageDraw.Draw(m).text((20, m.height / 2), texte, font=f, fill=255, anchor='lm')
    return m.crop(m.getbbox())


LETTRES_T = [2.32, 2.83, 3.44, 3.83]


def eris(t):
    img = FOND_GRIS.copy()
    n = bisect.bisect_right(LETTRES_T, t)
    m = lettres('ERIS'[:n], 300)
    flou = 10 * math.exp(-(t - LETTRES_T[n - 1]) / .05)
    if flou > .5: m = m.filter(ImageFilter.GaussianBlur(flou))
    a = np.asarray(m, np.float32)[..., None] / 255
    x, y = 120, T // 2 - m.height // 2
    img[y:y + m.height, x:x + m.width] = img[y:y + m.height, x:x + m.width] * (1 - a) + 22 * a
    return img


# ---------- 3. Images lumineuses + citations serif (biographie) ----------
def lumineuse(i):
    im = recadre(i, T, T).filter(ImageFilter.UnsharpMask(3, 110, 2))
    a = np.asarray(im, np.float32) / 255
    lum = a @ np.array([.299, .587, .114], np.float32)
    a = np.clip(lum[..., None] + (a - lum[..., None]) * 1.15, 0, 1)
    a = (a * a * (3 - 2 * a) * .45 + a * .55) * 255
    b = np.clip((np.asarray(Image.fromarray(a.astype(np.uint8)).resize((270, 270)), np.float32) - 160) / 95, 0, 1) * 255
    b = Image.fromarray(b.astype(np.uint8)).filter(ImageFilter.GaussianBlur(8)).resize((T, T), Image.BILINEAR)
    return a + np.asarray(b, np.float32) * .35


def citation(texte, taille=112, serrage=.72):
    f = ImageFont.truetype(SERIF_IT, taille)
    w = int(f.getlength(texte)) + 80
    m = Image.new('L', (w, int(taille * 1.6)), 0)
    ImageDraw.Draw(m).text((40, m.height / 2), texte, font=f, fill=255, anchor='lm')
    m = m.resize((int(w * serrage), m.height), Image.LANCZOS)
    ombre = np.asarray(m.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(14)), np.float32) / 255
    net = np.asarray(m, np.float32) / 255
    alpha = np.maximum(net, np.clip(ombre * 2.0, 0, 1) * .68)
    return np.dstack([np.repeat(net[..., None] * 255, 3, 2), alpha * 255]).astype(np.float32)


def poser(img, rgba, x, y):
    h, w = rgba.shape[:2]
    X0, Y0, X1, Y1 = max(x, 0), max(y, 0), min(x + w, T), min(y + h, T)
    part = rgba[Y0 - y:Y1 - y, X0 - x:X1 - x]
    a = part[..., 3:] / 255
    img[Y0:Y1, X0:X1] = img[Y0:Y1, X0:X1] * (1 - a) + part[..., :3] * a
    return img


IMG_DROP = [4, 9, 2, 17, 6, 14, 7, 10, 15, 5, 22, 11, 20, 1, 8, 21, 23, 18]
LUM = {i: lumineuse(i) for i in IMG_DROP}
CITATIONS = [(4.23, citation('“She was born a noble”')), (5.48, citation('“But raised by the sword”')),
             (6.73, citation('“She left without a word”')), (7.99, citation('“To become strong enough”'))]

# ---------- 4. Liste de points forts qui défile à gauche (biographie) ----------
POINTS = ['Pride', 'Anger', 'Stubbornness', 'Courage', 'Instinct', 'Honesty', 'Loyalty', 'Impatience', 'The sword',
          'Discipline', 'Training', 'Losing', 'Getting back up', 'Fear', 'Hiding fear', 'Family', 'Grief', 'Growing up',
          'Strength', 'Promises', 'Waiting', 'Love', 'Saying it badly', 'Devotion', 'Distance', 'Becoming worthy',
          'Scars', 'Resilience', 'Never running away', 'Respect', 'Honor', 'Trust', 'Ferocity', 'Coming back',
          'Keeping her word', 'Reunion', 'Partnership', 'Gentleness', 'Wildness', 'Nobility', 'Duality', 'A heart that burns']
_fl = ImageFont.truetype(SERIF, 34)
LISTE = Image.new('L', (470, 48 * len(POINTS) + 2 * T), 0)
for _i, _p in enumerate(POINTS):
    ImageDraw.Draw(LISTE).text((0, T * .55 + _i * 48), f'{_i + 1}. {_p}', font=_fl, fill=255)
LISTE_OMBRE = LISTE.filter(ImageFilter.MaxFilter(7)).filter(ImageFilter.GaussianBlur(6))
VITESSE = 48 * len(POINTS) / (DICO_T - LISTE_T)


def liste(img, t):
    y = int((t - LISTE_T) * VITESSE)
    m = np.asarray(LISTE.crop((0, y, 470, y + T)), np.float32)[..., None] / 255
    o = np.asarray(LISTE_OMBRE.crop((0, y, 470, y + T)), np.float32)[..., None] / 255
    img[:, 50:520] = img[:, 50:520] * (1 - np.clip(o * 1.6, 0, 1) * .7) * (1 - m) + 255 * m
    return img


# ---------- 5. Dictionnaire, 6. carton noir ----------
def dico():
    im = Image.new('RGB', (T, T), (250, 248, 247))
    d = ImageDraw.Draw(im)
    d.text((130, 330), 'noun', font=ImageFont.truetype(SERIF, 40), fill=(60, 60, 60))
    surl = Image.new('L', (T, T), 0)
    ImageDraw.Draw(surl).rounded_rectangle((110, 400, 470, 540), 30, fill=255)
    m = np.asarray(surl.filter(ImageFilter.GaussianBlur(6)), np.float32)[..., None] / 255
    a = np.asarray(im, np.float32) * (1 - m * .85) + np.array([240, 90, 120], np.float32) * m * .85
    im = Image.fromarray(a.astype(np.uint8))
    d = ImageDraw.Draw(im)
    d.text((130, 470), 'Eris', font=ImageFont.truetype(SANS, 130), fill=(25, 25, 25), anchor='lm')
    d.text((130, 580), 'e·ris / ˈɛr.ɪs', font=ImageFont.truetype(SERIF_IT, 64), fill=(30, 30, 30))
    for k, l in enumerate(['a girl who crossed the world and trained for years,', 'just to stand beside the one she loves']):
        d.text((130, 700 + k * 60), l, font=ImageFont.truetype(SERIF, 42), fill=(70, 70, 70))
    return np.asarray(im, np.float32)


DICO = dico()
CARTON_TXT = citation('“She came back for him.”', 96, .78)
WM = ImageFont.truetype(SANS, 34)


def rendu(n):
    t = n / FPS
    if t < LETTRES:
        img = pile(t)
    elif t < DROP:
        img = eris(t)
    elif t < DICO_T:
        k = bisect.bisect_right(KICKS, t) - 1
        u = t - KICKS[k]
        img = LUM[IMG_DROP[(k - 6) % len(IMG_DROP)]].copy()
        if t < LISTE_T:
            c = CITATIONS[bisect.bisect_right([a for a, _ in CITATIONS], t) - 1][1]
            img = poser(img, c, T // 2 - c.shape[1] // 2, int(T * .74))
        else:
            img = liste(img, t)
        img += (255 - img) * (.9 if KICKS[k] == DROP else .2) * math.exp(-u / .08)  # flash sur la coupe
    elif t < CARTON:
        img = DICO.copy()
    else:
        img = np.zeros((T, T, 3), np.float32)
        img = poser(img, CARTON_TXT, T // 2 - CARTON_TXT.shape[1] // 2, T // 2 - CARTON_TXT.shape[0] // 2)
    pil = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(pil)
    clair = t < DROP or DICO_T <= t < CARTON
    d.text((T - 24, 30), '@xefixx', font=WM, fill=(90, 90, 90) if clair else (235, 235, 235), anchor='ra',
           stroke_width=0 if clair else 2, stroke_fill=(30, 30, 30))
    img = np.asarray(pil, np.float32)
    if t > FIN - .6: img *= max(0, (FIN - t) / .6)
    return np.clip(img, 0, 255).astype(np.uint8).tobytes()


if __name__ == '__main__':
    ff = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{T}x{T}', '-r', str(FPS), '-i', '-',
                           '-i', str(SON), '-map', '0:v', '-map', '1:a', '-af', f'atrim=0:{FIN},afade=t=out:st={FIN - 1.5:.2f}:d=1.5',
                           '-c:v', 'libx264', '-crf', '19', '-preset', 'slow', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '192k',
                           '-movflags', '+faststart', '-t', str(FIN), SORTIE], stdin=subprocess.PIPE)
    with Pool(4) as pool:
        for octets in pool.imap(rendu, range(int(FIN * FPS)), chunksize=6):
            ff.stdin.write(octets)
    ff.stdin.close()
    ff.wait()
    print('ok', SORTIE)
