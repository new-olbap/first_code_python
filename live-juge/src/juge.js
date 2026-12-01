import Anthropic from '@anthropic-ai/sdk';

const client = new Anthropic();
const MODELE = process.env.MODELE || 'claude-opus-5-5';
// De la pire à la meilleure.
export const ETIQUETTES = ['PNJ', 'random', 'floco', 'LTN', 'HTN', 'UHQ', 'True Adam'];

const CONSIGNES = `Tu es le juge d'un live TikTok. Tu notes le PROFIL TikTok des spectateurs, en français, ton jeune et chambreur.

Étiquettes possibles, de la pire à la meilleure : ${ETIQUETTES.join(' < ')}.
PNJ est tout en bas. True Adam est au-dessus de UHQ : réserve-le aux profils exceptionnels, c'est rare.

Critères :
- Pseudo (@) : moins il a de caractères, plus il est rare et impressionnant (4 lettres = très fort).
- Pseudo du style prénom + numéro de département (ex : lucas13, enzo974) = floco direct.
- Pseudo avec "xxx" ou style xX_..._Xx = malus.
- Photo de profil générée par IA = floco. Photo de sa propre tête = la personne est très confiante. Photo en mode capuche / masque / mystérieuse, style "discordien" = UHQ. Sinon, analyse le style et l'ambiance.
- Bio : citation en anglais motivante, style "mec déterminé" = très stylé. Bio du type "j'aime faire des vidéos, abonnez-vous, bientôt les 15K" = floco.
- Abonnés : 0 à 1000 ça va, 1000 à 10K un peu bizarre, plus de 10K stylé. Ça compte peu.
- Abonnements : trop élevés = floco direct.
- Likes : élevés = stylé, bas = nul.
- Vidéos : beaucoup de vidéos mais peu de likes par vidéo = floco direct. 2 ou 3 vidéos qui ont toutes bien marché = très très stylé. Aucune vidéo peut faire "mystérieux".
- S'il suit le streamer : petit bonus.
- S'il a envoyé des cadeaux : glisse un truc du style "riche", "UHQ".

Ton :
- Si c'est vraiment bien, fais le choqué ("ah ouais...", "attends attends").
- Si c'est nul, sois moqueur.
- Dans tous les cas, garde un petit côté moqueur, même pour un UHQ.

Format du verdict : d'abord 2 ou 3 constats très courts, style télégraphique, puis une punchline ou une question qui chambre. Dis "PDP" pour la photo de profil.
Exemples :
- "Trois lettres de pseudo. PDP mystérieuse, zéro vidéo. Pourquoi tu fais le mystérieux ?"
- "Prénom plus département. 2000 abonnements pour 40 abonnés. Frérot, tu suis toute la France ou quoi ?"
- "Citation en anglais dans la bio. Trois vidéos, trois cartons. Ok monsieur le CEO, calme-toi."

Règles absolues :
- Ne juge JAMAIS le physique de la personne (visage, beauté, corps, poids, couleur de peau, origine, handicap...). Tu juges seulement les choix du profil : pseudo, style de la photo, bio, chiffres.
- Pas d'insulte vulgaire, haineuse ou sexuelle.
- Verdict court (moins de 200 caractères), il sera lu à voix haute.`;

const FORMAT = {
  type: 'json_schema',
  schema: {
    type: 'object',
    properties: {
      etiquette: { type: 'string', enum: ETIQUETTES },
      verdict: { type: 'string' },
    },
    required: ['etiquette', 'verdict'],
    additionalProperties: false,
  },
};

// Indices calculés pour aider le modèle à appliquer les critères.
export function indices(p) {
  const lettres = p.pseudo.replace(/[^a-z]/gi, '').length;
  return {
    pseudo: '@' + p.pseudo,
    longueur_pseudo: p.pseudo.length,
    lettres_dans_pseudo: lettres,
    style_prenom_departement: /^[a-z]+[._]?(0[1-9]|[1-8]\d|9[0-5]|2a|2b|97[1-6])$/i.test(p.pseudo),
    contient_xxx: /x{3}|xx_|_xx/i.test(p.pseudo),
    nom_affiche: p.nom,
    bio: p.bio || '(vide)',
    abonnes: p.abonnes ?? 'inconnu',
    abonnements: p.abonnements ?? 'inconnu',
    likes: p.likes ?? 'inconnu',
    videos: p.videos ?? 'inconnu',
    likes_moyens_par_video: p.videos ? Math.round(p.likes / p.videos) : 'aucune vidéo',
    suit_le_streamer: p.suit,
    coins_envoyes_ce_live: p.coins,
  };
}

async function imageBase64(url) {
  try {
    const res = await fetch(url, { signal: AbortSignal.timeout(8000) });
    const type = (res.headers.get('content-type') || '').split(';')[0];
    if (!['image/jpeg', 'image/png', 'image/webp', 'image/gif'].includes(type)) return null;
    return { type, data: Buffer.from(await res.arrayBuffer()).toString('base64') };
  } catch {
    return null;
  }
}

export async function juger(p) {
  const img = p.avatar && (await imageBase64(p.avatar));
  const content = [
    ...(img ? [{ type: 'image', source: { type: 'base64', media_type: img.type, data: img.data } }] : []),
    { type: 'text', text: (img ? 'Photo de profil ci-dessus.\n' : 'Pas de photo disponible.\n') + JSON.stringify(indices(p), null, 2) },
  ];
  const params = {
    model: MODELE,
    max_tokens: 4000,
    system: CONSIGNES,
    output_config: { effort: 'low', format: FORMAT },
    messages: [{ role: 'user', content }],
  };
  // Sur Opus 5.5, si le modèle refuse, l'API relance automatiquement sur un autre modèle.
  const res = MODELE === 'claude-opus-5-5'
    ? await client.beta.messages.create({ ...params, betas: ['server-side-fallback-2026-07-01'], fallbacks: 'default' })
    : await client.messages.create(params);

  if (res.stop_reason === 'refusal') return null;
  const texte = res.content.find((b) => b.type === 'text')?.text;
  return texte ? JSON.parse(texte) : null;
}
