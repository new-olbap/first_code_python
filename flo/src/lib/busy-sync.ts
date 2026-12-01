import type { SupabaseClient } from "@supabase/supabase-js";
import { busyFromIcs, calendarUrl } from "./busy";

// Relit les agendas connectés d'une entreprise (au plus toutes les 10 minutes), avant de proposer des créneaux.
// Rien sans CRON_SECRET (variable de Vercel, migration 0014) : la réservation ignore alors les agendas connectés.
export async function syncBusy(sb: SupabaseClient, where: { slug?: string; org?: string }) {
  const secret = process.env.CRON_SECRET;
  if (!secret) return;
  const { data } = await sb.rpc("busy_sources", { p_secret: secret, p_slug: where.slug ?? null, p_org: where.org ?? null });
  const now = Date.now(), from = new Date(now - 864e5), to = new Date(now + 62 * 864e5); // la réservation va à 60 jours
  await Promise.allSettled(((data ?? []) as { id: string; url: string; timezone: string }[]).map(async (s) => {
    let blocks: { s: string; e: string }[] | null = null, error: string | null = null;
    try {
      const url = calendarUrl(s.url);
      if (!url) throw new Error("Lien d’agenda non reconnu.");
      const res = await fetch(url, { signal: AbortSignal.timeout(5000), redirect: "error", headers: { accept: "text/calendar" } });
      if (!res.ok) throw new Error(res.status === 404 ? "Lien introuvable : il a peut-être été changé." : `L’agenda a répondu ${res.status}.`);
      const text = await res.text();
      if (text.length > 5_000_000 || !text.includes("BEGIN:VCALENDAR")) throw new Error("Ce lien ne donne pas un agenda iCal.");
      blocks = busyFromIcs(text, from, to, s.timezone).map((b) => ({ s: b.start, e: b.end }));
    } catch (e) {
      error = e instanceof Error && !/fetch|abort|timeout/i.test(e.message) ? e.message : "Agenda injoignable pour le moment.";
    }
    await sb.rpc("busy_replace", { p_secret: secret, p_source: s.id, p_blocks: blocks ?? [], p_error: error });
  }));
}
