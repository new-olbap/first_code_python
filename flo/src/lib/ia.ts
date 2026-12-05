// L'IA range les e-mails de l'artisan : demande d'un client, preuve d'une intervention passée, ou rien d'utile.
// Fournisseur au choix, par les variables de Vercel (API « chat/completions » compatible OpenAI) :
//   IA_API_KEY (obligatoire) · IA_API_URL (https://api.deepseek.com par défaut, https://api.mistral.ai/v1 pour Mistral) · IA_MODEL
export type MailIn = { id: string; from: string; to: string; date: string; subject: string; text: string; pieces_jointes?: string[] };
export type MailOut = {
  id: string; kind: "demande" | "intervention" | "devis" | "autre";
  first: string | null; last: string | null; email: string | null; phone: string | null; address: string | null;
  appareil: string | null; resume: string | null; a_repondre: boolean; entretien: boolean; done_on: string | null;
  objet: string | null; amount_cents: number | null;
};

const URL_IA = () => (process.env.IA_API_URL || "https://api.deepseek.com").replace(/\/+$/, "");
export const iaReady = () => !!process.env.IA_API_KEY;
// Montré à l'artisan avant qu'il connecte sa boîte : où partent ses e-mails.
export function iaProvider() {
  const host = new URL(URL_IA()).hostname;
  return host.endsWith("deepseek.com") ? "DeepSeek (Chine)" : host.endsWith("mistral.ai") ? "Mistral AI (France)" : host;
}

const PROMPT = `Tu aides un artisan (plombier, chauffagiste, électricien…) à ranger sa boîte mail. On te donne des e-mails en JSON.
Pour chacun, réponds avec un objet, dans {"mails": [...]}, avec exactement ces champs :
- "id" : le même id que l'e-mail.
- "type" : "demande" si un particulier ou un client demande un rendez-vous, un devis, un dépannage ou pose une question sur une intervention ;
  "intervention" si l'e-mail prouve qu'une intervention a eu lieu chez un client (facture, compte rendu, attestation d'entretien, passage confirmé) ;
  "devis" si l'artisan envoie un devis à un client (e-mail envoyé par l'artisan, devis dans le texte ou en pièce jointe) ;
  "autre" pour tout le reste (fournisseur, banque, administration, publicité, notification, newsletter, spam, devis reçu d'un fournisseur).
- "prenom", "nom", "email", "telephone", "adresse" : ceux du client (le particulier), jamais ceux de l'artisan ({artisan}).
  Pour un e-mail envoyé par l'artisan, le client est le destinataire.
- "appareil" : l'appareil concerné s'il est écrit (ex. "Chaudière Saunier Duval Thema"), sinon null.
- "resume" : la demande en une ou deux phrases, en français, pour l'artisan.
- "a_repondre" : true si c'est une demande qui attend encore une réponse ou une action de l'artisan.
- "entretien" : true si l'intervention est un entretien périodique (chaudière, pompe à chaleur, climatisation, ramonage…).
- "date_intervention" : la date de l'intervention au format AAAA-MM-JJ, sinon null.
- "objet" : pour un devis, ce qu'il couvre en quelques mots (ex. "Remplacement chauffe-eau 200 L"), sinon null.
- "montant" : pour un devis, le montant total en euros (nombre, ex. 1450.5) s'il est écrit, sinon null.
Ne devine jamais : une information qui n'est pas écrite vaut null. Aujourd'hui, nous sommes le {today}.`;

// Garde le message lui-même : sans l'historique cité (« Le … a écrit : », lignes « > »), et pas trop long.
export function trimMail(text: string, max = 1500) {
  const cut = text.search(/^(\s*>|.*(a écrit|wrote)\s*:\s*$|-{2,}\s*(message d'origine|original message)|de\s*:.*\n.*(envoyé|date)\s*:)/im);
  return (cut > 40 ? text.slice(0, cut) : text).replace(/\n{3,}/g, "\n\n").trim().slice(0, max);
}

const s = (v: unknown, max: number) => (typeof v === "string" && v.trim() && v.trim().toLowerCase() !== "null" ? v.trim().slice(0, max) : null);

// Réponse de l'IA → résultats sûrs : on ne garde que les e-mails demandés, des champs courts et bien formés.
export function readIa(raw: string, mails: MailIn[], today = new Date().toISOString().slice(0, 10)): MailOut[] {
  let list: unknown;
  try { list = (JSON.parse(raw) as { mails?: unknown }).mails; } catch { return []; }
  if (!Array.isArray(list)) return [];
  const ids = new Set(mails.map((m) => m.id)), seen = new Set<string>();
  return list.flatMap((x: Record<string, unknown>) => {
    const id = typeof x?.id === "string" ? x.id : null;
    if (!id || !ids.has(id) || seen.has(id)) return [];
    seen.add(id);
    const kind = x.type === "demande" || x.type === "intervention" || x.type === "devis" ? x.type : "autre";
    const eur = typeof x.montant === "number" ? x.montant : typeof x.montant === "string" ? Number(x.montant.replace(/[\s€]/g, "").replace(",", ".")) : NaN;
    const email = s(x.email, 254)?.toLowerCase() ?? null, phone = s(x.telephone, 30), date = s(x.date_intervention, 10);
    return [{
      id, kind,
      first: s(x.prenom, 80), last: s(x.nom, 80),
      email: email && /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email) ? email : null,
      phone: phone && /^[0-9+(). -]{6,30}$/.test(phone) ? phone : null,
      address: s(x.adresse, 300), appareil: s(x.appareil, 120), resume: s(x.resume, 1000),
      a_repondre: x.a_repondre === true, entretien: x.entretien === true,
      done_on: date && /^\d{4}-\d{2}-\d{2}$/.test(date) && !Number.isNaN(Date.parse(date)) && date <= today ? date : null,
      objet: kind === "devis" ? s(x.objet, 200) : null,
      amount_cents: kind === "devis" && Number.isFinite(eur) && eur > 0 && eur < 10_000_000 ? Math.round(eur * 100) : null,
    } satisfies MailOut];
  });
}

// Un appel pour quelques e-mails (8 au plus : réponse courte et rapide).
export async function analyseMails(mails: MailIn[], artisan: string): Promise<MailOut[]> {
  if (!mails.length) return [];
  const today = new Date().toISOString().slice(0, 10), url = URL_IA();
  const res = await fetch(`${url}/chat/completions`, {
    method: "POST",
    signal: AbortSignal.timeout(45_000),
    headers: { "content-type": "application/json", authorization: `Bearer ${process.env.IA_API_KEY}` },
    body: JSON.stringify({
      model: process.env.IA_MODEL || "deepseek-flash",
      temperature: 0,
      max_tokens: 4000,
      response_format: { type: "json_object" },
      ...(url.includes("deepseek.com") ? { thinking: { type: "disabled" } } : {}), // tri simple : pas besoin de réflexion
      messages: [
        { role: "system", content: PROMPT.replace("{artisan}", artisan).replace("{today}", today) },
        { role: "user", content: JSON.stringify(mails.map((m) => ({ ...m, text: trimMail(m.text) }))) },
      ],
    }),
  });
  if (!res.ok) throw new Error(res.status === 401 ? "Clé de l’IA refusée (IA_API_KEY)." : res.status === 402 ? "Plus de crédit sur le compte de l’IA." : `L’IA a répondu ${res.status}.`);
  const data = (await res.json()) as { choices?: { message?: { content?: string } }[] };
  return readIa(data.choices?.[0]?.message?.content ?? "", mails, today);
}
