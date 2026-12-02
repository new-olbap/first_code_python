import http from 'node:http';
import path from 'node:path';
import { readFileSync, readdirSync } from 'node:fs';
import { spawn } from 'node:child_process';
import { setTimeout as sleep } from 'node:timers/promises';
import { TikTokLiveConnection, WebcastEvent, ControlEvent } from 'tiktok-live-connector';
import { creerFile } from './file.js';
import { lireProfil } from './profil.js';
import { juger } from './juge.js';
import { creerSoiree } from './soiree.js';

const PSEUDO_LIVE = process.env.TIKTOK_PSEUDO;
const PORT = Number(process.env.PORT || 3000);
const AFFICHAGE_MS = Number(process.env.AFFICHAGE_MS || 8000);
const SUSPENSE_MS = Number(process.env.SUSPENSE_MS || 5000);
if (!PSEUDO_LIVE) throw new Error('Mets ton pseudo TikTok dans le fichier .env (TIKTOK_PSEUDO=...)');

const file = creerFile();
const coinsParPersonne = new Map(); // coins envoyés pendant ce live
const soiree = creerSoiree();
let enCours = null;
let votes = null; // { pour, contre } : ouverts seulement pendant l'affichage d'un verdict
let annonce = null; // bandeau « @x passe devant avec une Galaxie »
let montrerHall = false;

// ---------- Affichage OBS (page web + mises à jour en direct) ----------
const page = readFileSync(new URL('./affichage.html', import.meta.url));
const ecrans = new Set();
function diffuser() {
  const etat = JSON.stringify({
    enCours, file: file.apercu(10), suspense: SUSPENSE_MS, annonce, montrerHall, soiree: soiree.etat(),
    votes: votes && { pour: votes.pour.size, contre: votes.contre.size },
  });
  for (const res of ecrans) res.write(`data: ${etat}\n\n`);
}
// Les votes arrivent en rafale : on regroupe les mises à jour.
let diffusionPrevue = null;
function diffuserBientot() {
  diffusionPrevue ??= setTimeout(() => { diffusionPrevue = null; diffuser(); }, 300);
}
http.createServer((req, res) => {
  if (req.url === '/events') {
    res.writeHead(200, { 'content-type': 'text/event-stream', 'cache-control': 'no-cache' });
    ecrans.add(res);
    req.on('close', () => ecrans.delete(res));
    return diffuser();
  }
  if (req.url === '/edit/liste') {
    // Les images et le son de l'edit, déposés par toi dans src/edit/.
    let fichiers = [];
    try { fichiers = readdirSync(new URL('./edit/', import.meta.url)).sort(); } catch {}
    const ext = (f) => path.extname(f).toLowerCase();
    res.writeHead(200, { 'content-type': 'application/json' });
    return res.end(JSON.stringify({
      images: fichiers.filter((f) => ['.jpg', '.jpeg', '.png', '.webp', '.gif'].includes(ext(f))),
      son: fichiers.find((f) => ['.mp3', '.ogg', '.wav', '.m4a'].includes(ext(f))) ?? null,
    }));
  }
  const dossier = ['decor', 'edit'].find((d) => req.url.startsWith(`/${d}/`));
  if (dossier) {
    // basename : impossible de sortir du dossier avec ../
    const nom = path.basename(decodeURIComponent(req.url.slice(dossier.length + 2)));
    const type = {
      '.webp': 'image/webp', '.png': 'image/png', '.gif': 'image/gif', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.svg': 'image/svg+xml',
      '.mp3': 'audio/mpeg', '.ogg': 'audio/ogg', '.wav': 'audio/wav', '.m4a': 'audio/mp4',
    }[path.extname(nom).toLowerCase()];
    try {
      if (!type) throw new Error();
      const img = readFileSync(new URL(`./${dossier}/${nom}`, import.meta.url));
      res.writeHead(200, { 'content-type': type });
      return res.end(img);
    } catch {
      res.writeHead(404);
      return res.end();
    }
  }
  res.writeHead(200, { 'content-type': 'text/html; charset=utf-8' });
  res.end(page);
}).listen(PORT, () => console.log(`Affichage OBS : http://localhost:${PORT}`));

// ---------- Lecture des profils, espacée pour ne pas se faire bloquer par TikTok ----------
const profils = new Map();
let derniereLecture = Promise.resolve();
function profilDe(pseudo) {
  if (!profils.has(pseudo)) {
    const p = derniereLecture.then(() => lireProfil(pseudo));
    derniereLecture = p.then(() => sleep(1500));
    profils.set(pseudo, p);
  }
  return profils.get(pseudo);
}

// ---------- Voix (Windows), réglée selon l'étiquette ----------
const VOIX = {
  PNJ: { rate: 'slow', pitch: 'x-low' },        // robot monotone
  random: { rate: 'medium', pitch: 'medium' },
  floko: { rate: 'fast', pitch: 'x-high' },     // moqueuse
  LTN: { rate: 'slow', pitch: 'low' },          // blasée
  HTN: { rate: 'medium', pitch: 'medium' },
  UHQ: { rate: 'medium', pitch: 'low' },
  'True Adam': { rate: 'x-slow', pitch: 'x-low' }, // grave et lente
};
const xml = (s) => s.replace(/[<>&'"]/g, (c) => `&#${c.charCodeAt(0)};`);

function parler(texte, etiquette) {
  if (process.platform !== 'win32') return Promise.resolve();
  const v = VOIX[etiquette] ?? VOIX.random;
  const ssml = `<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" xml:lang="fr-FR"><prosody rate="${v.rate}" pitch="${v.pitch}">${xml(texte)}</prosody></speak>`;
  return new Promise((ok) => {
    // Texte passé par variable d'environnement : pas d'injection possible dans la commande.
    // Si la voix réglée échoue, on lit le texte normalement.
    const ps = spawn('powershell', ['-NoProfile', '-Command',
      'Add-Type -AssemblyName System.Speech; $s = New-Object System.Speech.Synthesis.SpeechSynthesizer; try { $s.SpeakSsml($env:SSML) } catch { $s.Speak($env:TEXTE) }'],
      { env: { ...process.env, TEXTE: texte, SSML: ssml }, stdio: 'ignore' });
    ps.on('exit', ok);
    ps.on('error', ok);
  });
}

// ---------- Lecture du live ----------
function personne(user) {
  const pseudo = user?.displayId || user?.uniqueId;
  if (!pseudo) return null;
  return {
    id: pseudo,
    pseudo,
    nom: user.nickname || pseudo,
    avatar: user.avatarLarge?.urlList?.[0] || user.avatarMedium?.urlList?.[0] || user.avatarThumb?.urlList?.[0] || '',
    bioLive: user.bioDescription || '',
  };
}

const live = new TikTokLiveConnection(PSEUDO_LIVE, { processInitialData: false });

live.on(WebcastEvent.CHAT, (data) => {
  const msg = data.comment?.trim() ?? '';
  // Vote du chat sur le verdict affiché : 1 = d'accord, 2 = pas d'accord (un vote par personne, modifiable).
  if (votes && (msg === '1' || msg === '2')) {
    const id = personne(data.user)?.id;
    if (!id) return;
    votes.pour.delete(id);
    votes.contre.delete(id);
    (msg === '1' ? votes.pour : votes.contre).add(id);
    return diffuserBientot();
  }
  if (!msg.toLowerCase().startsWith('!note')) return;
  const p = personne(data.user);
  if (!p) return;
  if (!data.userIdentity?.isFollowerOfAnchor) return console.log(`@${p.pseudo} ne te suit pas, ignoré`);
  file.ajouter({ ...p, suit: true });
  profilDe(p.pseudo);
  diffuser();
});

live.on(WebcastEvent.GIFT, (data) => {
  // Cadeaux en série : on attend la fin de la série pour compter le total.
  if (data.gift?.type === 1 && !data.repeatEnd) return;
  const p = personne(data.user);
  if (!p) return;
  const coins = (data.gift?.diamondCount || 1) * (data.repeatCount || 1);
  coinsParPersonne.set(p.id, (coinsParPersonne.get(p.id) || 0) + coins);
  // Un cadeau fait entrer dans la file même sans !note ni abonnement : la personne a payé.
  const { avant, apres } = file.cadeau({ ...p, suit: Boolean(data.userIdentity?.isFollowerOfAnchor) }, coins);
  const gagne = avant - apres;
  if (gagne > 0) {
    const cadeau = data.gift?.name ? `un(e) ${data.gift.name}` : 'un cadeau';
    annonce = {
      id: Date.now(),
      texte: apres === 0
        ? `@${p.pseudo} passe devant tout le monde avec ${cadeau} !`
        : `@${p.pseudo} gagne ${gagne} place${gagne > 1 ? 's' : ''} avec ${cadeau} !`,
    };
  }
  profilDe(p.pseudo);
  diffuser();
});

live.on(ControlEvent.DISCONNECTED, () => {
  console.log('Déconnecté du live, nouvelle tentative dans 10 s…');
  setTimeout(connecter, 10_000);
});

function connecter() {
  live.connect()
    .then((s) => console.log(`Connecté au live de @${PSEUDO_LIVE} (salle ${s.roomId})`))
    .catch((e) => {
      console.log(`Connexion impossible (${e.message}). Nouvel essai dans 10 s…`);
      setTimeout(connecter, 10_000);
    });
}
connecter();

// ---------- Boucle : une personne après l'autre ----------
for (;;) {
  const p = file.suivant();
  if (!p) { await sleep(1000); continue; }

  enCours = { ...p, etiquette: '…', verdict: '' };
  diffuser();
  try {
    const profil = (await profilDe(p.pseudo)) || {};
    const complet = {
      ...p,
      ...profil,
      avatar: p.avatar || profil.avatar,
      bio: profil.bio || p.bioLive,
      coins: coinsParPersonne.get(p.id) || 0,
    };
    // Temps de chargement minimum avant le verdict, pour le suspense.
    const [j] = await Promise.all([juger(complet), sleep(SUSPENSE_MS)]);
    if (!j) throw new Error("l'IA n'a pas voulu juger ce profil");
    enCours = { ...p, ...j };
    votes = { pour: new Set(), contre: new Set() };
    soiree.ajouter(p, j);
    diffuser();
    // La voix part après le son de révélation joué par l'affichage.
    await Promise.all([sleep(1500).then(() => parler(`${p.nom} : ${j.etiquette}. ${j.verdict}`, j.etiquette)), sleep(AFFICHAGE_MS)]);
    votes = null;
    // Tous les 5 verdicts, on montre le classement de la soirée pendant 6 secondes.
    if (soiree.etat().total % 5 === 0) {
      montrerHall = true;
      diffuser();
      await sleep(6000);
      montrerHall = false;
    }
  } catch (e) {
    console.error(`Pas de jugement pour @${p.pseudo} :`, e.message);
    votes = null;
  }
  // Personne après ? On revient à l'écran d'attente (classement de la soirée).
  if (!file.apercu(1).length) enCours = null;
  diffuser();
}
