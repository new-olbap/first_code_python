import { createClient } from "@/lib/supabase/server";
import { sendSms, smsNumber, smsTexts } from "@/lib/notify";
import { cronSecret } from "../secret";

// Tous les jours vers 17 h (vercel.json) : SMS de rappel aux clients qui ont un rendez-vous confirmé demain.
export async function GET(req: Request) {
  const secret = cronSecret(req);
  if (!secret) return new Response("Non autorisé", { status: 401 });
  if (!process.env.BREVO_API_KEY) return Response.json({ envoyes: 0, raison: "BREVO_API_KEY absente" });
  const sb = await createClient();
  const { data, error } = await sb.rpc("reminders_due", { p_secret: secret });
  if (error) return new Response(error.code === "42501" ? "Non autorisé" : "Erreur", { status: error.code === "42501" ? 401 : 500 });
  const rows = (data ?? []) as { id: string; org_name: string; org_phone: string | null; day: string; start_time: string; service: string | null; phone: string }[];
  const sent: string[] = [];
  for (const r of rows) {
    if (await sendSms(r.phone, smsTexts.rappel({ org: r.org_name, orgPhone: r.org_phone, day: r.day, time: r.start_time, service: r.service }))) sent.push(r.id);
  }
  // Marqués « rappelés » même sans mobile (fixe, numéro illisible) : on ne réessaie pas chaque jour. Un échec d'envoi, lui, n'est pas marqué.
  const skipped = rows.filter((r) => !smsNumber(r.phone)).map((r) => r.id);
  if (sent.length + skipped.length) await sb.rpc("reminders_sent", { p_secret: secret, p_ids: [...sent, ...skipped] });
  return Response.json({ a_rappeler: rows.length, envoyes: sent.length });
}
