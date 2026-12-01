import http from 'node:http';
import path from 'node:path';
import { readFileSync } from 'node:fs';
import { spawn } from 'node:child_process';
import { setTimeout as sleep } from 'node:timers/promises';
import { TikTokLiveConnection, WebcastEvent, ControlEvent } from 'tiktok-live-connector';
import { creerFile } from './file.js';
import { lireProfil } from './profil.js';
import { juger } from './juge.js';

const PSEUDO_LIVE = process.env.TIKTOK_PSEUDO;
const PORT = Number(process.env.PORT || 3000);
const AFFICHAGE_MS = Number(process.env.AFFICHAGE_MS || 8000);
const SUSPENSE_MS = Number(process.env.SUSPENSE_MS || 5000);
if (!PSEUDO_LIVE) throw new Error('Mets ton pseudo TikTok dans le fichier .env (TIKTOK_PSEUDO=...)');

const file = creerFile();
const coinsParPersonne = new Map(); // coins envoyés pendant ce live
let enCours = null;

// ---------- Affichage OBS (page web + mises à jour en direct) ----------
const page = readFileSync(new URL('./affichage.html', import.meta.url));
const ecrans = new Set();
function diffuser() {
  const etat = JSON.stringify({ enCours, file: file.apercu(10), suspense: SUSPENSE_MS });
  for (const res of ecrans) res.write(`data: ${etat}\n\n`);
}
http.createServer((req, res) => {
  if (req.url === '/events') {
    res.writeHead(200, { 'content-type': 'text/event-stream', 'cache-control': 'no-cache' });
    ecrans.add(res);
    req.on('close', () => ecrans.delete(res));
    return diffuser();
  }
  if (req.url.startsWith('/decor/')) {
    // basename : impossible de sortir du dossier decor avec ../
    const nom = path.basename(decodeURIComponent(req.url.slice(7)));
    const type = { '.webp': 'image/webp', '.png': 'image/png', '.gif': 'image/gif', '.jpg': 'image/jpeg', '.svg': 'image/svg+xml' }[path.extname(nom)];
    try {
      if (!type) throw new Error();
      const img = readFileSync(new URL(`./decor/${nom}`, import.meta.url));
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

// ---------- Voix (Windows) ----------
function parler(texte) {
  if (process.platform !== 'win32') return Promise.resolve();
  return new Promise((ok) => {
    // Texte passé par variable d'environnement : pas d'injection possible dans la commande.
    const ps = spawn('powershell', ['-NoProfile', '-Command',
      'Add-Type -AssemblyName System.Speech; (New-Object System.Speech.Synthesis.SpeechSynthesizer).Speak($env:TEXTE)'],
      { env: { ...process.env, TEXTE: texte }, stdio: 'ignore' });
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
  if (!data.comment?.trim().toLowerCase().startsWith('!note')) return;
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
  file.cadeau({ ...p, suit: Boolean(data.userIdentity?.isFollowerOfAnchor) }, coins);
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
    diffuser();
    await Promise.all([parler(`${p.nom} : ${j.etiquette}. ${j.verdict}`), sleep(AFFICHAGE_MS)]);
  } catch (e) {
    console.error(`Pas de jugement pour @${p.pseudo} :`, e.message);
    enCours = null;
    diffuser();
  }
}
