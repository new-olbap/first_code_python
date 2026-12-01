// L'IA lit la boîte mail : rattrapage des 18 derniers mois (par étapes), puis les nouveaux e-mails au fil de l'eau.
import type { SupabaseClient } from "@supabase/supabase-js";
import { analyseMails, iaReady, type MailOut } from "./ia";
import { readMails, repliedSince, searchUids, sentFolder, withMailbox, imapError, type Fetched } from "./imap";
import { canSeal, unseal } from "./secret-box";

export type MailAccount = {
  id: string; organization_id: string; email: string; host: string; secret: string;
  inbox_uid: number | null; uid_validity: number | null; backfill: Backfill | null; last_sync: string | null; last_error: string | null;
};
export type Found = { clients: number; demandes: number; entretiens: number };
export type Backfill = { todo: [string, number[]][]; total: number; done: number; found: Found };

export const mailReady = () => iaReady() && canSeal();
const MONTHS = 18, MAX = 3000, STEP = 32, BUDGET = 25_000;
const chunks = <T,>(a: T[], n: number) => Array.from({ length: Math.ceil(a.length / n) }, (_, i) => a.slice(i * n, i * n + n));
const box = (a: MailAccount) => ({ host: a.host, email: a.email, password: unseal(a.secret) });

// Résultats de l'IA → lignes pour mail_import (base). Une demande ne reste « à traiter » que si elle est récente et sans réponse.
async function items(mails: Fetched[], out: MailOut[], replied: (m: Fetched, o: MailOut) => Promise<boolean>) {
  const byId = new Map(mails.map((m) => [m.id, m]));
  return Promise.all(out.filter((o) => o.kind !== "autre").map(async (o) => {
    const m = byId.get(o.id)!;
    const recent = !!m.at && Date.now() - m.at.getTime() < 60 * 864e5;
    return {
      message_id: m.messageId ?? `${m.id}:${m.date}`, date: m.at?.toISOString() ?? null, kind: o.kind,
      email: o.email ?? (o.kind === "demande" ? m.fromAddress : null), phone: o.phone, first: o.first, last: o.last,
      address: o.address, appareil: o.appareil, resume: o.resume, entretien: o.entretien, done_on: o.done_on,
      a_repondre: o.kind === "demande" && o.a_repondre && recent && !(await replied(m, o)),
    };
  }));
}

async function analyse(mails: Fetched[], artisan: string) {
  return (await Promise.all(chunks(mails, 8).map((c) => analyseMails(c, artisan)))).flat();
}

// Une étape du rattrapage (25 secondes de travail au plus) ; la page la relance jusqu'à la fin.
export async function backfillStep(sb: SupabaseClient, acc: MailAccount, artisan: string): Promise<Backfill & { error?: string }> {
  const t0 = Date.now();
  let b = acc.backfill, pos = {};
  try {
    b = await withMailbox(box(acc), async (c) => {
      const sent = await sentFolder(c);
      let st = b;
      if (!st) { // La liste à lire : réception + envoyés (factures, attestations), les plus récents d'abord.
        const since = new Date(); since.setMonth(since.getMonth() - MONTHS);
        const folders = ["INBOX", ...(sent ? [sent] : [])];
        const todo: [string, number[]][] = [];
        for (const f of folders) todo.push([f, (await searchUids(c, f, since)).sort((x, y) => y - x).slice(0, MAX / folders.length)]);
        // Le tri continu reprendra juste après les e-mails du rattrapage : aucun e-mail arrivé entre-temps n'est sauté.
        const lock = await c.getMailboxLock("INBOX", { readOnly: true });
        try {
          const mb = c.mailbox as { uidValidity: bigint; uidNext: number };
          pos = { inbox_uid: mb.uidNext - 1, uid_validity: Number(mb.uidValidity) };
        } finally { lock.release(); }
        st = { todo, total: todo.reduce((n, [, u]) => n + u.length, 0), done: 0, found: { clients: 0, demandes: 0, entretiens: 0 } };
      }
      while (Date.now() - t0 < BUDGET) {
        const cur = st.todo.find(([, u]) => u.length);
        if (!cur) break;
        const take = cur[1].splice(0, STEP);
        const mails = await readMails(c, cur[0], take);
        const out = await analyse(mails, artisan);
        const rows = await items(mails, out, // Un e-mail envoyé par l'artisan (dossier Envoyés) n'est jamais une demande à traiter.
          async (m, o) => cur[0] !== "INBOX" || (!!sent && !!o.email && !!m.at && await repliedSince(c, sent, o.email, m.at)));
        if (rows.length) {
          const { data, error } = await sb.rpc("mail_import", { p_org: acc.organization_id, p_items: rows });
          if (error) throw new Error(`Enregistrement impossible (${error.message.slice(0, 150)}).`);
          for (const k of ["clients", "demandes", "entretiens"] as const) st.found[k] += (data as Found)[k] ?? 0;
        }
        st.done += take.length;
      }
      return st;
    });
    await sb.from("mail_accounts").update({ backfill: b, ...pos, last_error: null }).eq("id", acc.id);
    return b!;
  } catch (e) {
    const error = e instanceof Error && /IA|crédit|Enregistrement/.test(e.message) ? e.message : imapError(e);
    await sb.from("mail_accounts").update({ ...(b ? { backfill: b } : {}), last_error: error }).eq("id", acc.id);
    return { ...(b ?? { todo: [], total: 0, done: 0, found: { clients: 0, demandes: 0, entretiens: 0 } }), error };
  }
}

// Nouveaux e-mails depuis la dernière lecture (au plus toutes les 10 minutes, 30 e-mails à la fois).
// Appelé après l'affichage de l'Accueil et des Demandes : la page ne l'attend pas.
export async function syncNewMail(sb: SupabaseClient, userId: string, artisan: string) {
  if (!mailReady()) return;
  const { data } = await sb.from("mail_accounts").select("*").eq("user_id", userId).maybeSingle();
  const acc = data as MailAccount | null;
  if (!acc || (acc.last_sync && Date.now() - Date.parse(acc.last_sync) < 10 * 60_000)) return;
  await sb.from("mail_accounts").update({ last_sync: new Date().toISOString() }).eq("id", acc.id); // une seule lecture à la fois
  try {
    const next = await withMailbox(box(acc), async (c) => {
      const lock = await c.getMailboxLock("INBOX", { readOnly: true });
      let uids: number[] = [], validity = 0, top = 0;
      try {
        const mb = c.mailbox as { uidValidity: bigint; uidNext: number };
        validity = Number(mb.uidValidity); top = mb.uidNext - 1;
        if (acc.inbox_uid != null && acc.uid_validity === validity)
          uids = (((await c.search({ uid: `${acc.inbox_uid + 1}:*` }, { uid: true })) || []) as number[]).filter((u) => u > acc.inbox_uid!).sort((x, y) => x - y).slice(0, 30);
      } finally { lock.release(); }
      if (!uids.length) return { inbox_uid: acc.uid_validity === validity && acc.inbox_uid != null ? acc.inbox_uid : top, uid_validity: validity };
      const mails = await readMails(c, "INBOX", uids);
      const rows = await items(mails, await analyse(mails, artisan), async () => false);
      if (rows.length) {
        const { error } = await sb.rpc("mail_import", { p_org: acc.organization_id, p_items: rows });
        if (error) throw new Error(`Enregistrement impossible (${error.message.slice(0, 150)}).`);
      }
      return { inbox_uid: uids[uids.length - 1], uid_validity: validity };
    });
    await sb.from("mail_accounts").update({ ...next, last_error: null }).eq("id", acc.id);
  } catch (e) {
    await sb.from("mail_accounts").update({ last_error: e instanceof Error && /IA|crédit|Enregistrement/.test(e.message) ? e.message : imapError(e) }).eq("id", acc.id);
  }
}
