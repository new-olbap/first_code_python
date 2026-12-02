"""Monte un edit 1080x1080 à 60 i/s à partir d'images et d'un son (voir STYLES.md pour les effets et la recette).

Utilisation :
    python3 edits/monter_edit.py sortie.mp4              -> monte l'edit
    python3 edits/monter_edit.py --battements son.mp3    -> affiche les battements d'un nouveau son, à recopier dans BEATS

Les médias (images + son) vont dans edits/medias/ : ce dossier n'est pas envoyé sur GitHub.
"""
import bisect, math, random, subprocess, sys
from pathlib import Path
from multiprocessing import Pool
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

MEDIAS = Path(__file__).parent / 'medias'
SON = MEDIAS / 'musique.mp3'
SORTIE = sys.argv[1] if len(sys.argv) > 1 else 'edit.mp4'


def battements(fichier):
    """Repère les battements d'un son : les instants où le volume monte d'un coup."""
    pcm = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(fichier), '-ac', '1', '-ar', '11025', '-f', 's16le', '-'], capture_output=True).stdout
    d, pas = np.frombuffer(pcm, np.int16).astype(np.float32), 256
    e = np.sqrt([np.mean(d[i:i + pas] ** 2) for i in range(0, len(d) - pas, pas)])
    flux = np.maximum(0, np.diff(e))
    temps = []
    for i in range(2, len(flux) - 2):
        t = (i + 1) * pas / 11025
        if flux[i] > 3 * flux.mean() and flux[i] == flux[i - 2:i + 3].max() and (not temps or t - temps[-1] > .18): temps.append(round(t, 2))
    return temps


if SORTIE == '--battements':
    print(battements(sys.argv[2]))
    sys.exit()
T, FPS, FIN = 1080, 60, 33.2
POLICE = '/usr/share/fonts/opentype/inter/InterDisplay-Black.otf'
POLICE_FINE = '/usr/share/fonts/opentype/inter/Inter-SemiBold.otf'

# (fichier dans edits/medias/, centre du cadrage x, y entre 0 et 1 : où est le visage)
IMAGES = [
    ('edit1.jpg', .5, .3), ('edit2.jpg', .5, .45), ('edit3.jpg', .5, .2), ('edit4.jpg', .5, .4), ('edit5.jpg', .4, .45),
    ('edit6.jpg', .5, .4), ('edit7.jpg', .5, .45), ('edit8.jpg', .5, .4), ('edit9.jpg', .5, .45),
]

# ---------- Rythme : kicks de la musique (python3 edits/monter_edit.py --battements ...), puis les chapitres ----------
KICKS = [0.46, 0.93, 1.39, 2.32, 2.83, 3.44, 4.23, 4.88, 5.48, 6.08, 6.73, 7.34, 7.99, 8.59, 9.24, 9.89, 10.5, 11.1, 11.75, 12.35, 13.0,
         14.26, 14.91, 15.51, 16.11, 16.76, 17.37, 18.02, 18.62, 19.27, 19.88, 20.53, 21.13, 21.78, 22.38, 23.03,
         28.7, 29.3, 29.91, 30.56, 31.16, 31.81, 32.42]
MONTEE, DROP, ROUGE, CALME, FINAL, OUTRO = 2.32, 4.23, 14.26, 24.0, 28.7, 31.81
COUPES = [0.0, CALME, 26.19] + [k for k in KICKS if k < CALME or FINAL <= k <= OUTRO]
COUPES += [(a + b) / 2 for a, b in zip(KICKS, KICKS[1:]) if FINAL <= a and b <= OUTRO]  # 2e drop en double tempo
COUPES = sorted(c for c in COUPES if not MONTEE < c < DROP)  # la montée est un seul plan


def phase(c):
    if c < MONTEE: return 'intro'
    if c == MONTEE: return 'montee'
    if c < ROUGE: return 'drop'
    if c < CALME: return 'rouge'
    if c < FINAL: return 'calme'
    if c < OUTRO: return 'final'
    return 'outro'


PULSATIONS = [2.32, 2.83, 3.44, 3.8, 3.98, 4.1, 4.17]  # battements de cœur pendant la montée

random.seed(7)
ordre, transitions, pioche = [], [], []
for c in COUPES:
    special = {MONTEE: 2, DROP: 3, CALME: 2, 26.19: 3, OUTRO: 1}.get(c)
    if special is not None:
        ordre.append(special)
    else:
        if not pioche:
            pioche = [0, 1, 4, 5, 6, 7, 8]
            random.shuffle(pioche)
            if ordre and pioche[-1] == ordre[-1]: pioche.reverse()
        ordre.append(pioche.pop())
    transitions.append(random.choice(['zoom', 'whip', 'glitch', 'zoom', 'whipv', 'rouge']))
apres_drop = [c for c in COUPES if c >= DROP]
SEQUENCES = {  # « carte » = une grande photo qui arrive par-dessus ; « plein » = une image en plein écran pour respirer
    'drop': ['impact', 'carte', 'carte', 'carte', 'plein', 'carte', 'carte', 'carte', 'volet', 'carte', 'carte', 'carte', 'plein', 'carte', 'carte'],
    'rouge': ['rouge'] * 14 + ['nuit'],  # chapitre noir et blanc sauf le rouge, un seul passage bleu nuit à la fin
    'final': ['impact', 'carte', 'carte', 'carte', 'carte', 'nuit', 'carte', 'carte', 'carte', 'carte'],
}
EFFET = {}
for _ph, _seq in SEQUENCES.items():
    for _i, _c in enumerate(c for c in COUPES if phase(c) == _ph):
        EFFET[_c] = _seq[_i % len(_seq)]
DIST = np.hypot(*(np.mgrid[0:1080, 0:1080] - 540.)).astype(np.float32)


# ---------- Préparation des images : agrandies, nettes, étalonnage teal & orange ----------
def preparer(f):
    im = Image.open(MEDIAS / f).convert('RGB')
    if min(im.size) < 1300:
        k = 1300 / min(im.size)
        im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS).filter(ImageFilter.UnsharpMask(2, 70, 2))
    a = np.asarray(im, np.float32) / 255
    lum = a @ np.array([.299, .587, .114], np.float32)
    a = lum[..., None] + (a - lum[..., None]) * 1.22
    a = np.clip(a, 0, 1)
    a = a * a * (3 - 2 * a) * .4 + a * .6  # courbe en S : plus de contraste
    w = lum[..., None]
    a += (1 - w) * np.array([-.035, .015, .05], np.float32) + w * np.array([.05, .015, -.035], np.float32)
    return Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8))


SOURCES = [preparer(f) for f, _, _ in IMAGES]

yy, xx = np.mgrid[0:T, 0:T].astype(np.float32)
VIGNETTE = np.clip(1 - .6 * (((xx - T / 2) ** 2 + (yy - T / 2) ** 2) / (T * T / 2)) ** 1.3, 0, 1)[..., None]


def calque_texte(texte, police, taille, espacement, lueur, couleur_lueur):
    f = ImageFont.truetype(police, taille)
    largeur = sum(f.getlength(ch) for ch in texte) + espacement * (len(texte) - 1)
    h = int(taille * 1.6)
    masque = Image.new('L', (int(largeur) + 200, h), 0)
    d, x = ImageDraw.Draw(masque), 100
    for ch in texte:
        d.text((x, h / 2), ch, font=f, fill=255, anchor='lm')
        x += f.getlength(ch) + espacement
    halo = np.asarray(masque.filter(ImageFilter.GaussianBlur(lueur)), np.float32) / 255
    net = np.asarray(masque, np.float32) / 255
    rgb = net[..., None] * 255 + (1 - net[..., None]) * np.array(couleur_lueur, np.float32)
    alpha = np.maximum(net, np.clip(halo * 2.2, 0, 1) * .85)
    return Image.fromarray(np.dstack([rgb, alpha * 255]).astype(np.uint8), 'RGBA')




def masque_titre(texte, taille, espacement):
    f = ImageFont.truetype(POLICE, taille)
    largeur = sum(f.getlength(ch) for ch in texte) + espacement * (len(texte) - 1)
    m = Image.new('L', (int(largeur) + 80, int(taille * 1.1)), 0)
    d, x = ImageDraw.Draw(m), 40
    for ch in texte:
        d.text((x, m.height / 2), ch, font=f, fill=255, anchor='lm')
        x += f.getlength(ch) + espacement
    return m


MASQUE_3D = masque_titre('ERIS', 250, 28)
W3, H3 = MASQUE_3D.size
SORTIE_T = DROP - .05  # au drop, le mot fonce vers la caméra
# Face avant : dégradé chrome, du blanc vers le rouge.
_arrets = [(0, (255, 255, 255)), (.42, (255, 222, 200)), (.52, (255, 120, 90)), (1, (190, 15, 25))]
_v = np.linspace(0, 1, H3)
_cols = np.stack([np.interp(_v, [p for p, _ in _arrets], [c[i] for _, c in _arrets]) for i in range(3)], -1)
FACE = np.repeat(_cols[:, None, :], W3, 1).astype(np.float32)
SOUS_TITRE = calque_texte('ERIS BOREAS GREYRAT', POLICE_FINE, 44, 16, 10, (255, 150, 90))

rng0 = np.random.default_rng(3)
NB = 110
BRAISES = dict(x=rng0.uniform(0, T, NB), y=rng0.uniform(0, T, NB), vy=rng0.uniform(70, 260, NB), vx=rng0.uniform(10, 70, NB),
               r=rng0.uniform(1.2, 4.5, NB), ph=rng0.uniform(0, 6.3, NB))
BRAISE_COULEUR = np.array([255, 140, 50], np.float32)


# ---------- Outils ----------
def cadre(i, zoom, rot=0., dx=0., dy=0., fy=None, etx=1., ety=1.):
    im, (_, fx, fy0) = SOURCES[i], IMAGES[i]
    w, h = im.size
    s = min(w, h) / T / zoom
    cs, sn = math.cos(rot), math.sin(rot)
    demi = s * T / 2 * (abs(cs) + abs(sn))
    cx = min(max(fx * w, demi), w - demi) if demi < w / 2 else w / 2
    cy = min(max((fy0 if fy is None else fy) * h, demi), h - demi) if demi < h / 2 else h / 2
    a, b, d, e = s * cs / etx, -s * sn / ety, s * sn / etx, s * cs / ety
    ox, oy = T / 2 + dx, T / 2 + dy
    m = (a, b, cx - a * ox - b * oy, d, e, cy - d * ox - e * oy)
    return np.asarray(im.transform((T, T), Image.AFFINE, m, Image.BILINEAR), np.float32)


def poser(img, calque, echelle, alpha, cy, dx=0., dy=0.):
    w, h = int(calque.width * echelle), int(calque.height * echelle)
    if w < 2 or alpha <= 0: return img
    c = np.asarray(calque.resize((w, h), Image.BILINEAR), np.float32)
    x0, y0 = int(T / 2 - w / 2 + dx), int(cy - h / 2 + dy)
    X0, Y0, X1, Y1 = max(x0, 0), max(y0, 0), min(x0 + w, T), min(y0 + h, T)
    if X1 <= X0 or Y1 <= Y0: return img
    part = c[Y0 - y0:Y1 - y0, X0 - x0:X1 - x0]
    a = part[..., 3:] / 255 * alpha
    img[Y0:Y1, X0:X1] = img[Y0:Y1, X0:X1] * (1 - a) + part[..., :3] * a
    return img


def bloom(img, force):
    petit = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).resize((270, 270), Image.BILINEAR)
    b = np.clip((np.asarray(petit, np.float32) - 150) / 105, 0, 1) * 255
    b = Image.fromarray(b.astype(np.uint8)).filter(ImageFilter.GaussianBlur(9)).resize((T, T), Image.BILINEAR)
    return img + np.asarray(b, np.float32) * force


def braises(img, t, force):
    if force <= 0: return img
    B = BRAISES
    y = (B['y'] - B['vy'] * t) % (T + 60) - 30
    x = (B['x'] + B['vx'] * t + 25 * np.sin(t * 1.7 + B['ph'])) % T
    m = Image.new('L', (T // 2, T // 2), 0)
    d = ImageDraw.Draw(m)
    for xi, yi, ri, ph in zip(x / 2, y / 2, B['r'], B['ph']):
        lum = int(160 + 95 * math.sin(t * 9 + ph * 3))  # scintillement
        d.ellipse((xi - ri, yi - ri, xi + ri, yi + ri), fill=lum)
    m = m.filter(ImageFilter.GaussianBlur(1.6)).resize((T, T), Image.BILINEAR)
    a = np.asarray(m, np.float32)[..., None] / 255 * force
    return img + a * BRAISE_COULEUR * 1.4


def glitch(img, rng, force):
    for _ in range(int(4 + 8 * force)):
        y0, h = rng.integers(0, T - 20), rng.integers(8, 90)
        img[y0:y0 + h] = np.roll(img[y0:y0 + h], int(rng.normal(0, 90 * force)), axis=1)
        if rng.random() < .4:
            img[y0:y0 + h, :, 0] = np.roll(img[y0:y0 + h, :, 0], int(rng.normal(0, 30)), axis=1)
    return img


def separation_rgb(img, s):
    if s < 1: return img
    img[..., 0] = np.roll(img[..., 0], s, axis=1)
    img[..., 2] = np.roll(img[..., 2], -s, axis=1)
    return img


def flou_mouvement(img, px, axe):
    if px < 2: return img
    return sum(np.roll(img, int(px * j / 4), axis=axe) for j in range(5)) / 5


def coeffs(sortie, entree):
    """Coefficients PIL PERSPECTIVE : pour chaque point de sortie, où lire dans l'entrée."""
    A, B = [], []
    for (x, y), (X, Y) in zip(sortie, entree):
        A += [[x, y, 1, 0, 0, 0, -X * x, -X * y], [0, 0, 0, x, y, 1, -Y * x, -Y * y]]
        B += [X, Y]
    return tuple(np.linalg.solve(np.array(A, float), np.array(B, float)))


def projeter(X, Y, Z, ay, ax, D, F, cx, cy):
    x1, z1 = X * math.cos(ay) + Z * math.sin(ay), -X * math.sin(ay) + Z * math.cos(ay)
    y2, z2 = Y * math.cos(ax) - z1 * math.sin(ax), Y * math.sin(ax) + z1 * math.cos(ax)
    k = F / (D + z2)
    return cx + x1 * k, cy + y2 * k


def incliner(img, ay, ax):
    """Bascule toute l'image en 3D (agrandie pour ne pas voir les bords)."""
    if abs(ay) + abs(ax) < .005: return img
    r = [(-T / 2 * 1.2, -T / 2 * 1.2), (T / 2 * 1.2, -T / 2 * 1.2), (T / 2 * 1.2, T / 2 * 1.2), (-T / 2 * 1.2, T / 2 * 1.2)]
    dst = [projeter(X, Y, 0, ay, ax, 1600, 1600, T / 2, T / 2) for X, Y in r]
    pil = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))
    return np.asarray(pil.transform((T, T), Image.PERSPECTIVE, coeffs(dst, [(0, 0), (T, 0), (T, T), (0, T)]), Image.BILINEAR), np.float32)


def point(X, Y, Z, bascule, ox, ay, ax, D, F, cx, cy):
    """Lettre basculée autour de son axe horizontal, placée dans le mot, puis tout le mot incliné en 3D."""
    Y, Z = Y * math.cos(bascule) - Z * math.sin(bascule), Y * math.sin(bascule) + Z * math.cos(bascule)
    return projeter(X + ox, Y, Z, ay, ax, D, F, cx, cy)


def titre3d(img, t, cx, cy):
    """« ERIS » en 3D, en un seul bloc : arrive du fond en pivotant, fait un tour sur lui-même, puis fonce vers la caméra au drop."""
    F, PROF, N = 1600, 70, 14
    e = min(1, (t - MONTEE) / .35)
    D = 6000 - 4600 * ease_out_back(e)
    alpha = min(1, (t - MONTEE) / .1)
    s = min(1, max(0, (t - MONTEE - .6) / .55))
    tour = 360 * s * s * (3 - 2 * s)  # un tour complet, qui accélère puis ralentit
    ay = math.radians(-100 + 84 * e + tour + 4 * math.sin((t - MONTEE) * 1.4))
    ax = math.radians(9 + 2 * math.sin((t - MONTEE) * 1.1))
    if t > SORTIE_T:
        q = min(1, (t - SORTIE_T) / .2)
        D, alpha = D * (1 - .78 * q * q), 1 - q
    if alpha <= 0: return img
    rect = [(-W3 / 2, -H3 / 2), (W3 / 2, -H3 / 2), (W3 / 2, H3 / 2), (-W3 / 2, H3 / 2)]
    src = [(0, 0), (W3, 0), (W3, H3), (0, H3)]
    de_face = math.cos(ay) > 0
    # Du plus loin au plus proche : quand le mot est de dos, l'ordre des couches s'inverse et la face chrome est cachée.
    for k in (range(N, 0, -1) if de_face else range(1, N + 1)):
        try:
            c = coeffs([point(X, Y, PROF * k / N, 0, 0, ay, ax, D, F, cx, cy) for X, Y in rect], src)
        except np.linalg.LinAlgError:  # mot vu exactement de profil
            continue
        a = np.asarray(MASQUE_3D.transform((T, T), Image.PERSPECTIVE, c, Image.BILINEAR), np.float32)[..., None] / 255 * alpha
        f = 1 - k / N
        couleur = np.array([255, 150, 110]) if k == 1 else np.array([55, 4, 8]) * (1 - f) + np.array([150, 18, 26]) * f
        img = img * (1 - a) + couleur.astype(np.float32) * a
    if not de_face: return img
    try:
        c_face = coeffs([point(X, Y, 0, 0, 0, ay, ax, D, F, cx, cy) for X, Y in rect], src)
    except np.linalg.LinAlgError:
        return img
    xs = np.arange(W3)[None, :] + np.arange(H3)[:, None] * .6
    reflet = np.exp(-((xs - (-300 + (W3 + 900) * min(1, max(0, (t - MONTEE - 1.1) / .3)))) / 45) ** 2)[..., None]
    rgba = np.dstack([np.clip(FACE + reflet * 255, 0, 255), np.asarray(MASQUE_3D, np.float32)]).astype(np.uint8)
    fa = np.asarray(Image.fromarray(rgba, 'RGBA').transform((T, T), Image.PERSPECTIVE, c_face, Image.BILINEAR), np.float32)
    a = fa[..., 3:] / 255 * alpha
    return img * (1 - a) + fa[..., :3] * a


def flou_zoom(img, force):
    """Flou de vitesse vers le centre : on empile des copies de plus en plus zoomées."""
    if force < .01: return img
    pil, acc = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)), img.copy()
    for j in range(1, 6):
        c = T / (1 + force * j / 5)
        o = (T - c) / 2
        acc += np.asarray(pil.resize((T, T), Image.BILINEAR, box=(o, o, o + c, o + c)), np.float32)
    return acc / 6


def rouge_selectif(img):
    """Tout en noir et blanc sauf le rouge (ses cheveux, ses yeux)."""
    g = (img @ np.array([.299, .587, .114], np.float32))[..., None]
    m = np.clip((img[..., :1] - np.maximum(img[..., 1:2], img[..., 2:3]) - 25) / 60, 0, 1)
    return g * 1.05 + (img - g) * m * 1.3


def duotone(img):
    l = np.clip(img @ np.array([.299, .587, .114], np.float32) / 255, 0, 1)
    pts, cols = [0, .45, 1], [(8, 0, 14), (190, 18, 40), (255, 228, 210)]
    return np.stack([np.interp(l, pts, [c[i] for c in cols]) for i in range(3)], -1).astype(np.float32)


def vague(img, amp, t):
    """Ondulation horizontale, comme une onde de choc."""
    if amp < 1: return img
    dec = (amp * np.sin(np.arange(T) / 38 + t * 22)).astype(int)
    xs = (np.arange(T)[None, :] - dec[:, None]) % T
    return img[np.arange(T)[:, None], xs]


def lignes(img):
    """Flash « dessin au trait » : seulement les contours, blancs sur noir."""
    g = Image.fromarray(np.clip(img @ np.array([.299, .587, .114], np.float32), 0, 255).astype(np.uint8))
    e = np.clip(np.asarray(g.filter(ImageFilter.FIND_EDGES), np.float32) * 3.5, 0, 255)[..., None]
    return e * np.array([1, .88, .84], np.float32)


def triptyque(idx, u):
    """Trois bandes verticales, trois images, qui glissent en place l'une après l'autre."""
    out = np.zeros((T, T, 3), np.float32)
    w = T // 3
    for j, i in enumerate(idx):
        bande = cadre(i, 1.0)[:, j * w:(j + 1) * w]
        p = min(1, max(0, (u - .05 * j) / .14))
        dec = int((1 - p) ** 3 * T) * (1 if j % 2 else -1)
        if abs(dec) < T: out[:, j * w:(j + 1) * w] = np.roll(bande, dec, axis=0) * (1 if p > 0 else 0)
        if dec > 0: out[:dec, j * w:(j + 1) * w] = 0
        if dec < 0: out[T + dec:, j * w:(j + 1) * w] = 0
    for x in (w, 2 * w):
        out[:, x - 3:x + 3] = 255
    return out


def grille(idx, u, dur):
    """Quatre images en grille, puis la caméra plonge dans la première."""
    toile = np.zeros((T, T, 3), np.float32)
    h = T // 2
    for j, i in enumerate(idx):
        petit = np.asarray(Image.fromarray(np.clip(cadre(i, 1.05), 0, 255).astype(np.uint8)).resize((h - 8, h - 8)), np.float32)
        y, x = (j // 2) * h + 4, (j % 2) * h + 4
        toile[y:y + h - 8, x:x + h - 8] = petit
    p = min(1, u / (dur * .9))
    p = p * p * (3 - 2 * p)
    s, c = 1 + p, T / 2 - T / 4 * p
    pil = Image.fromarray(toile.astype(np.uint8))
    m = (1 / s, 0, c - T / 2 / s, 0, 1 / s, c - T / 2 / s)
    return np.asarray(pil.transform((T, T), Image.AFFINE, m, Image.BILINEAR), np.float32)


def cercle(avant, apres, p):
    """La nouvelle image s'ouvre en cercle depuis le centre, avec un anneau de lumière."""
    r = (1 - (1 - p) ** 3) * T * .78
    m = np.clip((r - DIST) / 6, 0, 1)[..., None]
    anneau = np.exp(-((DIST - r) / 10) ** 2)[..., None]
    return avant * (1 - m) + apres * m + anneau * np.array([255, 190, 150], np.float32)


_yy, _xx = np.mgrid[0:1080, 0:1080] - 540.
ANGLE = np.arctan2(_yy, _xx).astype(np.float32)
FOND_GRIS = np.clip(235 - DIST / 760 * 70, 0, 255)[..., None].repeat(3, 2).astype(np.float32)


def nuit(img):
    """Bichromie bleu nuit / rouge, comme le passage en couleur de l'edit BD."""
    l = np.clip(img @ np.array([.299, .587, .114], np.float32) / 255, 0, 1)
    pts, cols = [0, .5, 1], [(10, 14, 46), (226, 52, 74), (255, 226, 226)]
    return np.stack([np.interp(l, pts, [c[i] for c in cols]) for i in range(3)], -1).astype(np.float32)


def rayons(img, force, t, cx=540, cy=430):
    """Rayons de lumière dorée qui partent d'un point, comme une explosion de lumière."""
    if force < .01: return img
    a = np.arctan2(_yy + 540 - cy, _xx + 540 - cx)
    d = np.hypot(_yy + 540 - cy, _xx + 540 - cx)
    r = (.5 + .5 * np.sin(a * 23 + 1.7 * np.sin(a * 7 + t * 3))) ** 6 * np.clip(1 - d / 900, 0, 1)
    halo = np.exp(-d / 260)
    return img + ((r * .8 + halo)[..., None] * np.array([255, 196, 110], np.float32)) * force


CARTES = {}


def carte(i, c=880):
    """Photo avec bord blanc et ombre, prête à être empilée."""
    if (i, c) not in CARTES:
        ph = Image.fromarray(np.clip(cadre(i, 1.02), 0, 255).astype(np.uint8)).resize((c, c), Image.LANCZOS)
        toile = Image.new('RGBA', (c + 120, c + 120), (0, 0, 0, 0))
        ombre = Image.new('L', toile.size, 0)
        ImageDraw.Draw(ombre).rectangle((60 + 14, 60 + 22, 60 + c + 14, 60 + c + 22), fill=150)
        toile.putalpha(ombre.filter(ImageFilter.GaussianBlur(18)))
        toile.paste(Image.new('RGBA', (c + 24, c + 24), (250, 248, 244, 255)), (48, 48))
        toile.paste(ph, (60, 60))
        CARTES[i, c] = toile
    return CARTES[i, c]


def pile(coupes, ordre_, t):
    """Les photos s'empilent sur un fond gris, une par battement, légèrement de travers."""
    img = Image.fromarray(FOND_GRIS.astype(np.uint8))
    for j, c in enumerate(coupes):
        if c > t: break
        g = random.Random(j * 7 + 3)
        rot, dx, dy = g.uniform(-6, 6), g.uniform(-70, 70), g.uniform(-45, 45)
        p = min(1, (t - c) / .2)
        ech = .82 + .18 * ease_out_back(p)
        cte = carte(ordre_[j]).rotate(rot, Image.BILINEAR, expand=True)
        cte = cte.resize((int(cte.width * ech), int(cte.height * ech)), Image.BILINEAR)
        img.paste(cte, (int(T / 2 - cte.width / 2 + dx), int(T / 2 - cte.height / 2 + dy)), cte)
    return np.asarray(img, np.float32)


def rafale(k, t):
    """Après le drop : de grandes photos arrivent l'une sur l'autre, chacune d'un côté ; derrière, la photo floutée remplit l'écran."""
    fond = Image.fromarray(np.clip(cadre(ordre[k], 1.1), 0, 255).astype(np.uint8)).resize((108, 108)).filter(ImageFilter.GaussianBlur(3))
    img = Image.fromarray((np.asarray(fond.resize((T, T), Image.BILINEAR), np.float32) * .45).astype(np.uint8))
    serie, j = [], k
    while j >= 0 and EFFET.get(COUPES[j]) == 'carte' and len(serie) < 3:  # les 3 dernières photos de la série restent visibles
        serie.insert(0, j)
        j -= 1
    for j in serie:
        g = random.Random(j * 11 + 5)
        sx, sy = [(-1, 0), (1, 0), (0, -1), (0, 1)][j % 4]  # chaque photo arrive d'un côté différent
        p = min(1, (t - COUPES[j]) / .16)
        e = 1 - (1 - p) ** 3
        cte = carte(ordre[j], 860).rotate(g.uniform(-4, 4) + (1 - e) * (sx or sy) * 12, Image.BILINEAR, expand=True)
        x = T / 2 - cte.width / 2 + sx * T * (1 - e) + g.uniform(-30, 30)
        y = T / 2 - cte.height / 2 + sy * T * (1 - e) + g.uniform(-25, 25)
        img.paste(cte, (int(x), int(y)), cte)
    return np.asarray(img, np.float32)


MOTS = [(OUTRO, calque_texte('ERIS', POLICE, 130, 6, 14, (0, 0, 0))), (OUTRO + .3, calque_texte('BOREAS', POLICE, 130, 6, 14, (0, 0, 0))),
        (KICKS[-1], calque_texte('GREYRAT', POLICE, 130, 6, 14, (0, 0, 0)))]


def mots_finaux(img, t):
    """Le nom complet, mot par mot, en grosses lettres, aligné à gauche."""
    for j, (t0, cq) in enumerate(MOTS):
        if t < t0: continue
        p = min(1, (t - t0) / .1)
        ech = (1.25 - .25 * p) * .8
        w, h = int(cq.width * ech), int(cq.height * ech)
        c = np.asarray(cq.resize((w, h), Image.BILINEAR), np.float32)
        x0, y0 = 10, int(T * .5 + j * 128 - h / 2)
        part = img[y0:y0 + h, x0:x0 + w]
        c = c[:part.shape[0], :part.shape[1]]
        a = c[..., 3:] / 255 * p
        img[y0:y0 + c.shape[0], x0:x0 + c.shape[1]] = part * (1 - a) + c[..., :3] * a
    return img


def ease_out_back(x):
    c1 = 1.70158
    return 1 + (c1 + 1) * (x - 1) ** 3 + c1 * (x - 1) ** 2


# ---------- Une image de la vidéo ----------
def rendu(n):
    t = n / FPS
    rng = np.random.default_rng(n)
    k = bisect.bisect_right(COUPES, t) - 1
    debut = COUPES[k]
    fin = COUPES[k + 1] if k + 1 < len(COUPES) else FIN
    u, dur = t - debut, fin - debut
    ph = phase(debut)
    trans = transitions[k]
    flash, rouge, rgb, force_glitch, inverse = 0., 0., 2, 0., False
    force_braises, force_bloom, bandes = .35, .45, 0

    if ph == 'intro':
        # Calme et ciné : lente dérive, fondus enchaînés, bandes noires.
        # Intro : les photos s'empilent sur fond gris, une par battement.
        intro = [c for c in COUPES if c < MONTEE]
        img = pile(intro, [ordre[COUPES.index(c)] for c in intro], t)
        flash, force_braises, force_bloom, rgb = 0., 0., .25, 0
    elif ph == 'montee':
        # La caméra remonte le corps jusqu'au visage, battements de cœur, ça tremble et s'assombrit.
        p = u / dur
        pouls = sum(.07 * math.exp(-(t - tp) / .07) for tp in PULSATIONS if tp <= t)
        amp = 22 * p * p
        img = cadre(2, 1.0 + .45 * p * p + pouls, rot=.025 * p * p * math.sin(t * 37),
                    dx=rng.normal(0, amp), dy=rng.normal(0, amp), fy=.8 - .62 * (1 - (1 - p) ** 2))
        img *= .62 - .3 * p ** 2  # plus sombre pour que les lettres ressortent
        force_braises = .35 + 1.0 * p
        force_glitch = .6 * p ** 3 if rng.random() < p ** 3 else 0
        rgb = int(2 + 10 * p ** 2)
        if t > DROP - .15: flash = ((t - (DROP - .15)) / .15) ** 2
    elif ph == 'calme':
        # Accalmie : deux plans lents avec bandes noires (comme l'edit au crayon et la cinématique), puis la lumière remonte.
        p = u / dur
        if debut == CALME:
            img = cadre(2, 1.15, fy=.25 + .45 * p) * .7  # travelling lent du visage vers les épées
        else:
            img = cadre(3, 1.05 + .3 * p * p) * (.55 + .45 * p)
            if u < .4: img = img * (u / .4) + cadre(2, 1.15, fy=.7) * .7 * (1 - u / .4)  # fondu enchaîné
            if t > FINAL - .2: flash = ((t - (FINAL - .2)) / .2) ** 2
        force_braises, force_bloom, rgb, bandes = .5, .4, 1, 110
    elif ph in ('drop', 'rouge', 'final'):
        # Après le drop : un effet différent à chaque coupe, et une caméra 3D qui tourne doucement au lieu de vibrer.
        eff = EFFET[debut]
        etx = ety = 1.
        if eff == 'etirement':  # étirement élastique : l'image s'allonge puis revient en rebondissant
            r = math.exp(-u / .1) * math.cos(u * 34)
            ety, etx = 1 + .42 * r, 1 - .14 * r
        zoom = 1.1 + .1 * math.exp(-u / .07) + .04 * u / dur
        if eff == 'traverse' and u < .18: zoom = 1.1 + 1.6 * (1 - u / .18) ** 2  # on traverse l'image en zoom
        if eff == 'tourbillon' and u < .2:  # arrive en tournant, avec flou de rotation
            a = 1.7 * (1 - u / .2) ** 2
            img = sum(cadre(ordre[k], zoom + .15, a + j * .07) for j in range(3)) / 3
        elif eff == 'carte':
            img = rafale(k, t)
        elif eff == 'triptyque':
            img = triptyque([ordre[k], (ordre[k] + 3) % 9, (ordre[k] + 6) % 9], u)
        elif eff == 'grille':
            img = grille([ordre[k], (ordre[k] + 2) % 9, (ordre[k] + 4) % 9, (ordre[k] + 6) % 9], u, dur)
        else:
            img = cadre(ordre[k], zoom, 0., 0., 0., None, etx, ety)
        if eff == 'zoomflou': img = flou_zoom(img, .35 * math.exp(-u / .07))
        if eff == 'impact': img = rayons(flou_zoom(img, .6 * math.exp(-u / .1)), 1.4 * math.exp(-u / .25), t)
        if eff == 'rayons': img = rayons(img, .7 * math.exp(-u / .15), t)
        if eff == 'trainee': img = flou_mouvement(img, 260 * math.exp(-u / .07), 1)
        if eff == 'traineev': img = flou_mouvement(img, 260 * math.exp(-u / .07), 0)
        if eff == 'surimpression' and u < .22 and k > 0:  # les deux images se superposent en lumière, puis l'ancienne s'efface
            av = cadre(ordre[k - 1], 1.12) * (1 - u / .22)
            img = 255 - (255 - av) * (255 - img * (u / .22)) / 255
        if eff == 'volet' and u < .2 and k > 0:  # la nouvelle image glisse par-dessus l'ancienne
            x = int(T * (1 - (1 - u / .2) ** 3))
            av = cadre(ordre[k - 1], 1.12)
            img = np.concatenate([img[:, T - x:], av[:, :T - x]], 1) if x > 0 else av
            if 0 < x < T - 4: img[:, x - 3:x + 3] = 255
        if eff == 'nuit': img = nuit(img)
        if eff == 'traverse' and u < .18: img = flou_zoom(img, .5 * (1 - u / .18))
        if eff == 'cercle' and u < .2 and k > 0: img = cercle(cadre(ordre[k - 1], 1.1), img, u / .2)
        if eff == 'rouge': img = rouge_selectif(flou_zoom(img, .3 * math.exp(-u / .08)))  # entrée en flou radial, comme l'edit 1
        if eff == 'vague': img = vague(img, 45 * math.exp(-u / .14), t)
        if eff not in ('triptyque', 'grille'):
            img = incliner(img, .1 * math.sin(t * 1.6), .05 * math.sin(t * 1.15))
        flash = (1.0 * math.exp(-u / .1)) if eff == 'impact' else .18 * math.exp(-u / .05)
        rgb = 3
        force_braises = .9 if ph == 'final' else .6
        force_bloom = .55
    else:
        # Fin : dernier portrait, lente poussée, nom qui apparaît, fondu.
        img = cadre(1, 1.05 + .12 * u / (FIN - OUTRO))
        flash = .7 * math.exp(-u / .1) + (.35 * math.exp(-(t - KICKS[-1]) / .08) if t >= KICKS[-1] else 0)
        force_braises, force_bloom = 1.0, .7
        img = mots_finaux(img, t)

    if force_glitch > 0: img = glitch(img, rng, force_glitch)
    # Titre 3D « ERIS », par-dessus tout le reste pour rester net.
    if MONTEE <= t < SORTIE_T + .2: img = titre3d(img, t, T / 2, T * .5)
    img = separation_rgb(img, rgb)
    img = bloom(img, force_bloom)
    img = braises(img, t, force_braises)
    if rouge: img = img + (np.array([255, 30, 50], np.float32) - img) * rouge
    img = img * VIGNETTE
    img = img + (255 - img) * min(flash, 1)
    if inverse: img = 255 - img
    img += np.repeat(np.repeat(rng.normal(0, 3.5, (T // 2, T // 2, 1)), 2, 0), 2, 1).astype(np.float32)  # grain fin
    if bandes: img[:bandes] = 0; img[T - bandes:] = 0  # bandes noires ciné, qui s'ouvrent d'un coup au drop
    if t > FIN - .35: img *= max(0, (FIN - t) / .35)
    return np.clip(img, 0, 255).astype(np.uint8).tobytes()


if __name__ == '__main__':
    ff = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{T}x{T}', '-r', str(FPS), '-i', '-',
                           '-i', str(SON), '-map', '0:v', '-map', '1:a', '-af', f'atrim=0:{FIN},afade=t=out:st={FIN - .4:.2f}:d=0.4',
                           '-c:v', 'libx264', '-crf', '20', '-preset', 'slow', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '192k',
                           '-movflags', '+faststart', '-t', str(FIN), SORTIE], stdin=subprocess.PIPE)
    with Pool(4) as pool:
        for octets in pool.imap(rendu, range(int(FIN * FPS)), chunksize=6):
            ff.stdin.write(octets)
    ff.stdin.close()
    ff.wait()
    print('ok', SORTIE)
