import { createClient } from "@/lib/supabase/server";
import { sendSms, smsNumber, smsTexts } from "@/lib/notify";
import { cronSecret } from "../secret";

// Tous les jours vers 17 h (vercel.json), SMS aux clients :
// 1. rappel des rendez-vous confirmés de demain (avec le lien pour annuler ou déplacer) ;
// 2. demande d'avis Google après une intervention terminée (une fois par client) ;
// 3. entretien annuel à refaire dans les 30 jours (une fois par échéance).
export async function GET(req: Request) {
  const secret = cronSecret(req);
  if (!secret) return new Response("Non autorisé", { status: 401 });
  if (!process.env.BREVO_API_KEY) return Response.json({ envoyes: 0, raison: "BREVO_API_KEY absente" });
  const site = process.env.NEXT_PUBLIC_SITE_URL ?? new URL(req.url).origin;
  const sb = await createClient();
  const [rappels, avis, entretiens] = await Promise.all([
    sb.rpc("reminders_due", { p_secret: secret }), sb.rpc("reviews_due", { p_secret: secret }), sb.rpc("maintenance_sms_due", { p_secret: secret }),
  ]);
  const error = rappels.error ?? avis.error ?? entretiens.error;
  if (error) return new Response(error.code === "42501" ? "Non autorisé" : "Erreur", { status: error.code === "42501" ? 401 : 500 });

  // Un numéro qui ne reçoit pas de SMS (fixe, illisible) est marqué comme traité, pour ne pas réessayer chaque jour ; un échec d'envoi, non.
  const done = async <T,>(rows: T[], phone: (r: T) => string, text: (r: T) => string) => {
    const out: T[] = [];
    for (const r of rows) if (!smsNumber(phone(r)) || (await sendSms(phone(r), text(r)))) out.push(r);
    return out;
  };

  type Rappel = { id: string; org_name: string; org_phone: string | null; day: string; start_time: string; service: string | null; phone: string; token: string };
  const r1 = await done((rappels.data ?? []) as Rappel[], (r) => r.phone,
    (r) => smsTexts.rappel({ org: r.org_name, orgPhone: r.org_phone, day: r.day, time: r.start_time, service: r.service }, `${site}/rdv/${r.token}`));
  if (r1.length) await sb.rpc("reminders_sent", { p_secret: secret, p_ids: r1.map((r) => r.id) });

  type Avis = { customer_id: string; org_name: string; review_url: string; phone: string; first_name: string | null };
  const r2 = await done((avis.data ?? []) as Avis[], (r) => r.phone, (r) => smsTexts.avis(r.org_name, r.review_url, r.first_name));
  if (r2.length) await sb.rpc("reviews_sent", { p_secret: secret, p_customers: r2.map((r) => r.customer_id) });

  type Entretien = { customer_id: string; service_id: string; due_on: string; last_day: string; org_name: string; slug: string; service: string; phone: string };
  const r3 = await done((entretiens.data ?? []) as Entretien[], (r) => r.phone, (r) => smsTexts.entretien(r.org_name, r.service, r.last_day, `${site}/r/${r.slug}`));
  if (r3.length) await sb.rpc("maintenance_sms_sent", { p_secret: secret, p_rows: r3.map(({ customer_id, service_id, due_on }) => ({ customer_id, service_id, due_on })) });

  return Response.json({ rappels: r1.length, avis: r2.length, entretiens: r3.length });
}
