// Lecture de la boîte mail de l'artisan (IMAP, mot de passe d'application), en lecture seule.
import { ImapFlow } from "imapflow";
import PostalMime from "postal-mime";
import { htmlToText } from "./inbound";
import type { MailIn } from "./ia";

// Seuls ces serveurs sont contactés (le serveur de Flo ne se connecte pas à n'importe quelle adresse donnée par un utilisateur).
export const PROVIDERS = {
  "Gmail": "imap.gmail.com", "Orange / Wanadoo": "imap.orange.fr", "SFR / Neuf": "imap.sfr.fr", "Free": "imap.free.fr",
  "Bouygues (Bbox)": "imap4.bbox.fr", "La Poste": "imap.laposte.net", "Outlook / Hotmail": "outlook.office365.com",
  "Yahoo": "imap.mail.yahoo.com", "iCloud": "imap.mail.me.com", "OVH": "ssl0.ovh.net", "IONOS": "imap.ionos.fr",
  "GMX": "imap.gmx.com", "Infomaniak": "mail.infomaniak.com",
} as const;
const HOSTS = new Set<string>(Object.values(PROVIDERS));
export const knownHost = (h: string) => HOSTS.has(h);

// Adresse e-mail → serveur de sa messagerie, quand on le connaît (sinon l'artisan le choisit dans la liste).
export function guessHost(email: string) {
  const d = email.split("@")[1]?.toLowerCase() ?? "";
  const rules: [RegExp, string][] = [
    [/^(gmail|googlemail)\.com$/, "imap.gmail.com"], [/^(orange|wanadoo)\.fr$/, "imap.orange.fr"], [/^(sfr|neuf)\.fr$/, "imap.sfr.fr"],
    [/^free\.fr$/, "imap.free.fr"], [/^bbox\.fr$/, "imap4.bbox.fr"], [/^laposte\.net$/, "imap.laposte.net"],
    [/^(outlook|hotmail|live)\.[a-z.]+$|^msn\.com$/, "outlook.office365.com"], [/^yahoo\.[a-z.]+$/, "imap.mail.yahoo.com"],
    [/^(icloud|me|mac)\.com$/, "imap.mail.me.com"], [/^gmx\.[a-z.]+$/, "imap.gmx.com"],
  ];
  return rules.find(([r]) => r.test(d))?.[1] ?? null;
}

export type Box = { host: string; email: string; password: string; port?: number; secure?: boolean }; // port/secure : pour les tests

export async function withMailbox<T>(box: Box, fn: (c: ImapFlow) => Promise<T>): Promise<T> {
  const c = new ImapFlow({
    host: box.host, port: box.port ?? 993, secure: box.secure ?? true, auth: { user: box.email, pass: box.password },
    logger: false, connectionTimeout: 10_000, greetingTimeout: 10_000, socketTimeout: 30_000,
  });
  c.on("error", () => {}); // coupure ou délai dépassé : l'appel en cours échoue déjà, sans faire planter le serveur
  await c.connect();
  try { return await fn(c); } finally { await c.logout().catch(() => c.close()); }
}

// Erreur de connexion → phrase pour l'artisan.
export function imapError(e: unknown) {
  const m = e instanceof Error ? `${e.message} ${(e as { responseText?: string }).responseText ?? ""}` : "";
  if (/auth|login|credentials|password|invalid/i.test(m)) return "Adresse ou mot de passe refusé : utilisez un mot de passe d’application (voir l’aide).";
  if (/timeout|ENOTFOUND|ECONNREFUSED|ETIMEDOUT/i.test(m)) return "La messagerie ne répond pas pour le moment.";
  return "Lecture de la boîte impossible pour le moment.";
}

// Le dossier des e-mails envoyés (son nom change d'une messagerie à l'autre).
export async function sentFolder(c: ImapFlow) {
  return (await c.list()).find((f) => f.specialUse === "\\Sent")?.path ?? null;
}

export async function searchUids(c: ImapFlow, folder: string, since: Date) {
  const lock = await c.getMailboxLock(folder, { readOnly: true });
  try { return ((await c.search({ since }, { uid: true })) || []) as number[]; } finally { lock.release(); }
}

// Un e-mail échangé avec ce client depuis cette date ? Dans Envoyés avec { to } : la demande a eu sa réponse ;
// dans la réception avec { from } : le client a répondu au devis.
export async function mailedSince(c: ImapFlow, folder: string, who: { to: string } | { from: string }, since: Date) {
  const lock = await c.getMailboxLock(folder, { readOnly: true });
  try { return (((await c.search({ ...who, since }, { uid: true })) || []) as number[]).length > 0; } finally { lock.release(); }
}

export type Fetched = MailIn & { messageId: string | null; fromAddress: string | null; at: Date | null };

const addr = (a?: { name?: string; address?: string }) => (a ? [a.name, a.address && `<${a.address}>`].filter(Boolean).join(" ") : "");

// Les e-mails demandés (300 Ko au plus chacun : les pièces jointes ne servent pas).
export async function readMails(c: ImapFlow, folder: string, uids: number[]): Promise<Fetched[]> {
  if (!uids.length) return [];
  const out: Fetched[] = [], lock = await c.getMailboxLock(folder, { readOnly: true });
  try {
    for await (const m of c.fetch(uids, { uid: true, envelope: true, source: { maxLength: 300_000 } }, { uid: true })) {
      if (!m.source) continue;
      const p = await PostalMime.parse(m.source).catch(() => null);
      const d = p?.date ?? m.envelope?.date, at = d ? new Date(d) : null;
      out.push({
        id: `${folder}:${m.uid}`,
        messageId: (p?.messageId ?? m.envelope?.messageId ?? null)?.slice(0, 300) ?? null,
        fromAddress: (p?.from?.address ?? m.envelope?.from?.[0]?.address ?? null)?.toLowerCase() ?? null,
        from: addr(p?.from ?? m.envelope?.from?.[0]),
        to: (p?.to ?? m.envelope?.to ?? []).map(addr).join(", ").slice(0, 300),
        date: at && !Number.isNaN(at.getTime()) ? at.toISOString().slice(0, 10) : "",
        at: at && !Number.isNaN(at.getTime()) ? at : null,
        subject: (p?.subject ?? m.envelope?.subject ?? "").slice(0, 200),
        text: (p?.text?.trim() ? p.text : htmlToText(p?.html ?? "")).slice(0, 20_000),
        pieces_jointes: (p?.attachments ?? []).map((a) => a.filename ?? "").filter(Boolean).slice(0, 5).map((f) => f.slice(0, 80)),
      });
    }
  } finally { lock.release(); }
  return out;
}
