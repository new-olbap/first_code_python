"use server";
import { createClient, getSession } from "@/lib/supabase/server";
import { backfillStep, mailReady, type MailAccount } from "@/lib/mail-sync";

export type Progress = { total: number; done: number; found: { clients: number; demandes: number; entretiens: number }; error?: string };

// Une étape du rattrapage ; la page la relance tant qu'il reste des e-mails à lire.
export async function rattrapageEtape(): Promise<Progress> {
  const s = await getSession();
  const empty = { total: 0, done: 0, found: { clients: 0, demandes: 0, entretiens: 0 } };
  if (!s?.organization || !mailReady()) return { ...empty, error: "La lecture des e-mails n’est pas activée." };
  const sb = await createClient();
  const { data } = await sb.from("mail_accounts").select("*").eq("user_id", s.user.id).maybeSingle();
  if (!data) return { ...empty, error: "Aucune boîte mail connectée." };
  const { total, done, found, error } = await backfillStep(sb, data as MailAccount, s.organization.name);
  return { total, done, found, error };
}
