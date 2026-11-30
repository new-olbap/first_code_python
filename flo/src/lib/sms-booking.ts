import type { SupabaseClient } from "@supabase/supabase-js";
import { bookingUrl } from "./booking";
import { sendSms, smsTexts } from "./notify";

// Prévient le client par SMS quand sa réservation en ligne est acceptée ou refusée (rien sans BREVO_API_KEY).
export async function smsBooking(sb: SupabaseClient, appointmentId: string, accepted: boolean) {
  if (!process.env.BREVO_API_KEY) return;
  const [{ data: rows }, { data: org }] = await Promise.all([
    sb.rpc("agenda", { p_id: appointmentId }),
    // shortcut: une seule entreprise par utilisateur (comme dans l'app).
    sb.from("organizations").select("name, phone, slug").limit(1).maybeSingle(),
  ]);
  const a = (rows as { day: string; start_time: string; service_name: string | null; customer_phone: string | null }[] | null)?.[0];
  if (!a?.customer_phone || !org) return;
  const r = { org: org.name as string, orgPhone: org.phone as string | null, day: a.day, time: a.start_time, service: a.service_name };
  const booking = await bookingUrl(org.slug as string);
  // Jeton du lien « annuler ou déplacer » (migration 0015), lu à part : sans lui, le SMS part sans le lien.
  const { data: t } = accepted ? await sb.from("appointments").select("client_token").eq("id", appointmentId).maybeSingle() : { data: null };
  const lien = t?.client_token ? booking.replace(/\/r\/[^/]+$/, `/rdv/${t.client_token}`) : undefined;
  await sendSms(a.customer_phone, accepted ? smsTexts.confirme(r, lien) : smsTexts.refuse(r, booking));
}
