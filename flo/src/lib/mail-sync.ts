// L'IA lit la boîte mail : rattrapage des 18 derniers mois (par étapes), puis les nouveaux e-mails au fil de l'eau.
import type { SupabaseClient } from "@supabase/supabase-js";
import { analyseMails, iaReady, type MailOut } from "./ia";
import { readMails, mailedSince, searchUids, sentFolder, withMailbox, imapError, type Fetched } from "./imap";
import type { ImapFlow } from "imapflow";
import { canSeal, unseal } from "./secret-box";

export type MailAccount = {
  id: string; organization_id: string; email: string; host: string; secret: string;
  inbox_uid: number | null; uid_validity: number | null; sent_uid: number | null; sent_validity: number | null;
  backfill: Backfill | null; last_sync: string | null; last_error: string | null;
};
export type Found = { clients: number; demandes: number; entretiens: number; devis: number };
export type Backfill = { todo: [string, number[]][]; total: number; done: number; found: Found; started_at?: string };

export const mailReady = () => iaReady() && canSeal();
const MONTHS = 18, MAX = 3000, STEP = 32, BUDGET = 25_000;
const EMPTY: Found = { clients: 0, demandes: 0, entretiens: 0, devis: 0 };
const chunks = <T,>(a: T[], n: number) => Array.from({ length: Math.ceil(a.length / n) }, (_, i) => a.slice(i * n, i * n + n));
const box = (a: MailAccount) => ({ host: a.host, email: a.email, password: unseal(a.secret) });
const failure = (e: unknown) => (e instanceof Error && /IA|crédit|Enregistrement/.test(e.message) ? e.message : imapError(e));

// Déjà réglé ? Demande reçue : l'artisan a écrit au client depuis. Devis envoyé : le client a répondu depuis.
type Done = (m: Fetched, o: MailOut) => Promise<boolean>;
const doneCheck = (c: ImapFlow, sent: string | null): Done => async (m, o) => {
  if (!o.email || !m.at) return false;
  if (o.kind === "devis") return mailedSince(c, "INBOX", { from: o.email }, m.at);
  return !!sent && mailedSince(c, sent, { to: o.email }, m.at);
};

// Résultats de l'IA → lignes pour mail_import (base). Une demande ne reste « à traiter » que si elle est reçue, récente et
// sans réponse ; un devis ne compte que s'il est envoyé par l'artisan (pas un devis de fournisseur reçu).
// contacts : chaque e-mail reçu règle les devis en attente de son expéditeur (tri continu).
// Nom affiché à côté de l'adresse du client (« Léa Rey <lea@…> »), quand l'IA n'a pas trouvé de nom dans le texte.
export function displayName(header: string, email: string | null) {
  const part = email ? header.split(",").find((x) => x.toLowerCase().includes(email)) : undefined;
  const n = part?.replace(/<[^>]*>/g, "").replace(/["']/g, "").trim();
  if (!n || n.includes("@")) return { first: null, last: null };
  const w = n.split(/\s+/).slice(0, 4);
  return w.length > 1 ? { first: w[0].slice(0, 80), last: w.slice(1).join(" ").slice(0, 80) } : { first: null, last: w[0].slice(0, 80) };
}

async function items(mails: Fetched[], out: MailOut[], done: Done, contacts = false) {
  const byId = new Map(mails.map((m) => [m.id, m]));
  const rows = await Promise.all(out.map(async (o) => {
    const m = byId.get(o.id)!, inbox = m.id.startsWith("INBOX:");
    if (o.kind === "autre" || (o.kind === "devis" && inbox)) return null;
    const recent = !!m.at && Date.now() - m.at.getTime() < 60 * 864e5;
    const email = o.email ?? (o.kind === "demande" ? m.fromAddress : null);
    const shown = o.first || o.last ? { first: o.first, last: o.last } : displayName(inbox ? m.from : m.to, email);
    return {
      message_id: m.messageId ?? `${m.id}:${m.date}`, date: m.at?.toISOString() ?? null, kind: o.kind,
      email, phone: o.phone, first: shown.first, last: shown.last,
      address: o.address, appareil: o.appareil, resume: o.resume, entretien: o.entretien, done_on: o.done_on,
      objet: o.objet, amount_cents: o.amount_cents,
      a_repondre: o.kind === "demande" && inbox && o.a_repondre && recent && !(await done(m, o)),
      answered: o.kind === "devis" && (await done(m, o)),
    };
  }));
  const seen = contacts ? mails.filter((m) => m.id.startsWith("INBOX:") && m.fromAddress)
    .map((m) => ({ message_id: `${m.messageId ?? m.id}#contact`, date: m.at?.toISOString() ?? null, kind: "contact", email: m.fromAddress })) : [];
  return [...rows.filter((r) => r !== null), ...seen];
}

async function analyse(mails: Fetched[], artisan: string) {
  return (await Promise.all(chunks(mails, 8).map((c) => analyseMails(c, artisan)))).flat();
}

async function save(sb: SupabaseClient, org: string, rows: unknown[]) {
  if (!rows.length) return EMPTY;
  const { data, error } = await sb.rpc("mail_import", { p_org: org, p_items: rows });
  if (error) throw new Error(`Enregistrement impossible (${error.message.slice(0, 150)}).`);
  return data as Found;
}

// Position actuelle d'un dossier (dernier e-mail, numérotation), et les e-mails arrivés depuis `last` (30 au plus).
async function folderNews(c: ImapFlow, folder: string, last: number | null, validity: number | null) {
  const lock = await c.getMailboxLock(folder, { readOnly: true });
  try {
    const mb = c.mailbox as { uidValidity: bigint; uidNext: number }, v = Number(mb.uidValidity), top = mb.uidNext - 1;
    if (last == null || validity !== v) return { uids: [] as number[], uid: top, validity: v };
    const uids = (((await c.search({ uid: `${last + 1}:*` }, { uid: true })) || []) as number[]).filter((u) => u > last).sort((x, y) => x - y).slice(0, 30);
    return { uids, uid: uids.length ? uids[uids.length - 1] : last, validity: v };
  } finally { lock.release(); }
}

// Une étape du rattrapage (25 secondes de travail au plus) ; la page la relance jusqu'à la fin.
export async function backfillStep(sb: SupabaseClient, acc: MailAccount, artisan: string): Promise<Backfill & { error?: string }> {
  const t0 = Date.now();
  let b = acc.backfill, pos = {};
  try {
    b = await withMailbox(box(acc), async (c) => {
      const sent = await sentFolder(c);
      let st = b;
      if (!st) { // La liste à lire : réception + envoyés (factures, devis), les plus récents d'abord.
        const since = new Date(); since.setMonth(since.getMonth() - MONTHS);
        const folders = ["INBOX", ...(sent ? [sent] : [])];
        const todo: [string, number[]][] = [];
        for (const f of folders) todo.push([f, (await searchUids(c, f, since)).sort((x, y) => y - x).slice(0, MAX / folders.length)]);
        // Le tri continu reprendra juste après les e-mails du rattrapage : aucun e-mail arrivé entre-temps n'est sauté.
        const ib = await folderNews(c, "INBOX", null, null);
        pos = { inbox_uid: ib.uid, uid_validity: ib.validity };
        if (sent) { const sb2 = await folderNews(c, sent, null, null); pos = { ...pos, sent_uid: sb2.uid, sent_validity: sb2.validity }; }
        st = { todo, total: todo.reduce((n, [, u]) => n + u.length, 0), done: 0, found: { ...EMPTY }, started_at: new Date().toISOString() };
      }
      while (Date.now() - t0 < BUDGET) {
        const cur = st.todo.find(([, u]) => u.length);
        if (!cur) break;
        const take = cur[1].splice(0, STEP);
        const mails = await readMails(c, cur[0], take);
        const found = await save(sb, acc.organization_id, await items(mails, await analyse(mails, artisan), doneCheck(c, sent)));
        for (const k of Object.keys(EMPTY) as (keyof Found)[]) st.found[k] = (st.found[k] ?? 0) + (found[k] ?? 0);
        st.done += take.length;
      }
      return st;
    });
    await sb.from("mail_accounts").update({ backfill: b, ...pos, last_error: null }).eq("id", acc.id);
    return b!;
  } catch (e) {
    const error = failure(e);
    await sb.from("mail_accounts").update({ ...(b ? { backfill: b } : {}), last_error: error }).eq("id", acc.id);
    return { ...(b ?? { todo: [], total: 0, done: 0, found: { ...EMPTY } }), error };
  }
}

// Nouveaux e-mails reçus et envoyés depuis la dernière lecture (au plus toutes les 10 minutes).
// Appelé après l'affichage de l'Accueil et des Demandes : la page ne l'attend pas.
export async function syncNewMail(sb: SupabaseClient, userId: string, artisan: string) {
  if (!mailReady()) return;
  const { data } = await sb.from("mail_accounts").select("*").eq("user_id", userId).maybeSingle();
  const acc = data as MailAccount | null;
  if (!acc || (acc.last_sync && Date.now() - Date.parse(acc.last_sync) < 10 * 60_000)) return;
  await sb.from("mail_accounts").update({ last_sync: new Date().toISOString() }).eq("id", acc.id); // une seule lecture à la fois
  try {
    const next = await withMailbox(box(acc), async (c) => {
      const sent = await sentFolder(c);
      const ib = await folderNews(c, "INBOX", acc.inbox_uid, acc.uid_validity);
      const se = sent ? await folderNews(c, sent, acc.sent_uid, acc.sent_validity) : null;
      const mails = [...await readMails(c, "INBOX", ib.uids), ...(se && sent ? await readMails(c, sent, se.uids) : [])];
      if (mails.length) await save(sb, acc.organization_id, await items(mails, await analyse(mails, artisan), doneCheck(c, sent), true));
      return { inbox_uid: ib.uid, uid_validity: ib.validity, ...(se ? { sent_uid: se.uid, sent_validity: se.validity } : {}) };
    });
    await sb.from("mail_accounts").update({ ...next, last_error: null }).eq("id", acc.id);
  } catch (e) {
    await sb.from("mail_accounts").update({ last_error: failure(e) }).eq("id", acc.id);
  }
}
