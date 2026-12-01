import { createClient } from "@/lib/supabase/server";
import { fmt } from "@/lib/dates";
import { sendMail } from "@/lib/notify";
import { cronSecret } from "../secret";

type Rdv = { time: string; customer: string | null; service: string | null; address: string | null; pending: boolean };
const SITE = process.env.NEXT_PUBLIC_SITE_URL ?? "https://flo-theta-gray.vercel.app";
const n = (k: number, one: string, many: string) => `${k} ${k > 1 ? many : one}`;

// Tous les jours vers 6 h (vercel.json) : point du matin par e-mail, ses rendez-vous du jour et les demandes à traiter.
export async function GET(req: Request) {
  const secret = cronSecret(req);
  if (!secret) return new Response("Non autorisé", { status: 401 });
  if (!process.env.BREVO_API_KEY || !process.env.MAIL_FROM) return Response.json({ envoyes: 0, raison: "BREVO_API_KEY ou MAIL_FROM absente" });
  const sb = await createClient();
  const { data, error } = await sb.rpc("morning_digest", { p_secret: secret });
  if (error) return new Response(error.code === "42501" ? "Non autorisé" : "Erreur", { status: error.code === "42501" ? 401 : 500 });
  let sent = 0;
  for (const p of (data ?? []) as { email: string; first_name: string | null; org_name: string; day: string; rdv: Rdv[] | null; new_requests: number }[]) {
    const rdv = p.rdv ?? [];
    const subject = rdv.length ? `Votre journée : ${n(rdv.length, "rendez-vous", "rendez-vous")}` : `${n(p.new_requests, "demande", "demandes")} à traiter`;
    const lines = [
      `Bonjour${p.first_name ? ` ${p.first_name}` : ""},`, "",
      rdv.length ? `Vos rendez-vous du ${fmt(p.day, { weekday: "long", day: "numeric", month: "long" })} :` : "Pas de rendez-vous aujourd'hui.",
      ...rdv.map((r) => `- ${r.time} · ${[r.customer, r.service, r.address].filter(Boolean).join(" · ") || "Rendez-vous"}${r.pending ? " (à confirmer)" : ""}`),
      "",
      p.new_requests ? `${n(p.new_requests, "demande", "demandes")} à traiter chez ${p.org_name} : ${SITE}/demandes` : `Agenda : ${SITE}/agenda`,
      "", "Bonne journée !", "Flo", "",
      "Pour ne plus recevoir ce point du matin : Paramètres > Mon profil.",
    ];
    if (await sendMail(p.email, subject, lines.join("\n"))) sent++;
  }
  return Response.json({ envoyes: sent });
}
