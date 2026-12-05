"use server";
import { redirect } from "next/navigation";
import { go } from "@/lib/form";
import { createClient, getSession } from "@/lib/supabase/server";
import { backfillStep, mailReady, type Found, type MailAccount } from "@/lib/mail-sync";

export type Progress = { total: number; done: number; found: Found; error?: string };

// Une étape du rattrapage ; la page la relance tant qu'il reste des e-mails à lire.
export async function rattrapageEtape(): Promise<Progress> {
  const s = await getSession();
  const empty = { total: 0, done: 0, found: { clients: 0, demandes: 0, entretiens: 0, devis: 0 } };
  if (!s?.organization || !mailReady()) return { ...empty, error: "La lecture des e-mails n’est pas activée." };
  const sb = await createClient();
  const { data } = await sb.from("mail_accounts").select("*").eq("user_id", s.user.id).maybeSingle();
  if (!data) return { ...empty, error: "Aucune boîte mail connectée." };
  const { total, done, found, error } = await backfillStep(sb, data as MailAccount, s.organization.name);
  return { total, done, found, error };
}

// Refaire le rattrapage (ex. après une mise à jour de Flo) : rien n'est créé en double, les e-mails déjà lus sont reconnus.
export async function refaireRattrapage() {
  const s = await getSession();
  if (!s?.organization) redirect("/connexion");
  const sb = await createClient();
  await sb.from("mail_accounts").update({ backfill: null, last_error: null }).eq("user_id", s.user.id);
  go("/parametres/boite-mail", "info", "Rattrapage remis à zéro : lancez-le pour relire la boîte.");
}
