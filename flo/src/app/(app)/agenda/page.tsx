import Link from "next/link";
import { ChevronLeft, ChevronRight, Navigation, Plus } from "lucide-react";
import Card from "@/components/Card";
import { Notice, primaryBtn, secondaryBtn } from "@/components/ui";
import { addDays, addMonths, fmt, isIsoDate, nowTimeIn, startOfMonth, startOfWeek, todayIn } from "@/lib/dates";
import { createClient, getSession } from "@/lib/supabase/server";
import { getTeam } from "@/lib/team";
import { syncBusy } from "@/lib/busy-sync";
import { toMin } from "./grid";
import TimeGrid, { type Busy } from "./TimeGrid";
import { STATUS_CLS, type AgendaRow } from "./types";

const VUES = { jour: "Jour", semaine: "Semaine", mois: "Mois" } as const;
type Vue = keyof typeof VUES;

// Une couleur par personne (lisible sur fond sombre), dans l'ordre fixe des membres.
const COULEURS = ["#60a5fa", "#f472b6", "#34d399", "#fbbf24", "#a78bfa", "#f87171", "#22d3ee", "#a3e635"];

export default async function Agenda({ searchParams }: { searchParams: Promise<{ vue?: string; date?: string; qui?: string; erreur?: string; info?: string }> }) {
  const sp = await searchParams;
  const session = (await getSession())!;
  const today = todayIn(session.organization!.timezone);
  const vue: Vue = sp.vue && sp.vue in VUES ? (sp.vue as Vue) : "semaine";
  const date = isIsoDate(sp.date) ? sp.date : today;

  const from = vue === "jour" ? date : vue === "semaine" ? startOfWeek(date) : startOfWeek(startOfMonth(date));
  const days = Array.from({ length: vue === "jour" ? 1 : vue === "semaine" ? 7 : 42 }, (_, i) => addDays(from, i));
  const [prev, next] = vue === "jour" ? [addDays(date, -1), addDays(date, 1)]
    : vue === "semaine" ? [addDays(date, -7), addDays(date, 7)] : [addMonths(date, -1), addMonths(date, 1)];
  const title = vue === "jour" ? fmt(date, { weekday: "long", day: "numeric", month: "long", year: "numeric" })
    : vue === "semaine" ? `Semaine du ${fmt(days[0], { day: "numeric", month: "long" })} au ${fmt(days[6], { day: "numeric", month: "long", year: "numeric" })}`
    : fmt(date, { month: "long", year: "numeric" });

  const sb = await createClient();
  await syncBusy(sb, { org: session.organization!.id });
  const [{ data }, team, { data: occupe }] = await Promise.all([
    sb.rpc("agenda", { p_from: days[0], p_to: days[days.length - 1] }), getTeam(sb),
    sb.rpc("busy_agenda", { p_from: days[0], p_to: days[days.length - 1] }), // moments occupés des agendas connectés (migration 0017)
  ]);
  team.sort((x, y) => x.user_id.localeCompare(y.user_id));
  const couleur = Object.fromEntries(team.map((m, i) => [m.user_id, COULEURS[i % COULEURS.length]]));
  const qui = team.some((m) => m.user_id === sp.qui) ? sp.qui! : null; // « voir seulement Lucas »
  const byDay = new Map<string, AgendaRow[]>();
  for (const a of (data ?? []) as AgendaRow[]) if (!qui || a.staff_id === qui) byDay.set(a.day, [...(byDay.get(a.day) ?? []), a]);
  const busy = new Map<string, Busy[]>();
  for (const b of (occupe ?? []) as Busy[]) if (!qui || b.user_id === qui) busy.set(b.day, [...(busy.get(b.day) ?? []), b]);
  const url = (v: Vue, d: string, q = qui) => `/agenda?vue=${v}&date=${d}${q ? `&qui=${q}` : ""}`;
  // Tournée du jour (vue Jour) : mes rendez-vous avec une adresse, dans l'ordre, ouverts dans Google Maps depuis ma position.
  // shortcut: 10 arrêts au plus (limite de Google Maps), sans optimiser l'ordre ; à revoir si les artisans s'en servent.
  const stops = vue === "jour" ? (byDay.get(date) ?? []).filter((a) => a.staff_id === session.user.id && a.status !== "cancelled" && a.customer_address).map((a) => a.customer_address!).slice(0, 10) : [];
  const tournee = stops.length ? `https://www.google.com/maps/dir/?${new URLSearchParams({ api: "1", travelmode: "driving", destination: stops.at(-1)!, ...(stops.length > 1 ? { waypoints: stops.slice(0, -1).join("|") } : {}) })}` : null;

  return (
    <main className="space-y-5">
      <Card className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h1 className="text-2xl font-bold first-letter:uppercase">{title}</h1>
          <div className="flex flex-wrap gap-2">
            {tournee && <a href={tournee} target="_blank" rel="noopener noreferrer" className={`${secondaryBtn} flex items-center gap-2`}><Navigation size={18} aria-hidden /> Itinéraire du jour ({stops.length})</a>}
            <Link href={`/agenda/nouveau?date=${vue === "jour" ? date : today}`} className={`${primaryBtn} flex items-center gap-2`}>
              <Plus size={18} aria-hidden /> Nouveau RDV
            </Link>
          </div>
        </div>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex gap-1">
            <Link href={url(vue, prev)} aria-label="Précédent" className={secondaryBtn}><ChevronLeft size={18} /></Link>
            <Link href={url(vue, today)} className={secondaryBtn}>Aujourd’hui</Link>
            <Link href={url(vue, next)} aria-label="Suivant" className={secondaryBtn}><ChevronRight size={18} /></Link>
          </div>
          <nav className="flex gap-1" aria-label="Affichage">
            {(Object.keys(VUES) as Vue[]).map((v) => (
              <Link key={v} href={url(v, date)} aria-current={v === vue ? "page" : undefined}
                className={`px-3 py-2 text-sm font-medium ${v === vue ? "bg-ink text-bg" : "bg-surface text-muted hover:text-ink"}`}>{VUES[v]}</Link>
            ))}
          </nav>
        </div>
        {team.length > 1 && (
          <nav className="flex flex-wrap gap-2 text-sm" aria-label="Personnes">
            <Link href={url(vue, date, null)} aria-current={!qui ? "page" : undefined} className={`px-3 py-1.5 ${!qui ? "bg-ink text-bg" : "bg-surface text-muted hover:text-ink"}`}>Toute l’équipe</Link>
            {team.map((m) => (
              <Link key={m.user_id} href={url(vue, date, m.user_id)} aria-current={qui === m.user_id ? "page" : undefined}
                className={`flex items-center gap-2 px-3 py-1.5 ${qui === m.user_id ? "bg-ink text-bg" : "bg-surface text-muted hover:text-ink"}`}>
                <span aria-hidden className="h-3 w-3 rounded-full" style={{ background: couleur[m.user_id] }} />{m.name}
              </Link>
            ))}
          </nav>
        )}
        <Notice erreur={sp.erreur} info={sp.info} />
      </Card>

      {vue === "mois" ? (
        <Card className="p-2 md:p-3">
          <div className="grid grid-cols-7 text-center text-xs font-semibold text-muted">
            {["Lun", "Mar", "Mer", "Jeu", "Ven", "Sam", "Dim"].map((d) => <span key={d} className="py-2">{d}</span>)}
          </div>
          <div className="grid grid-cols-7 gap-px bg-line">
            {days.map((d) => {
              const list = byDay.get(d) ?? [];
              return (
                <Link key={d} href={url("jour", d)} className={`min-h-20 bg-bg p-1.5 text-left hover:bg-surface md:min-h-28 ${d.slice(0, 7) !== date.slice(0, 7) ? "opacity-40" : ""}`}>
                  <span className={`inline-block px-1.5 text-sm font-semibold ${d === today ? "bg-accent-2 text-black" : ""}`}>{Number(d.slice(8))}</span>
                  <span className="mt-1 hidden space-y-0.5 md:block">
                    {list.slice(0, 3).map((a) => (
                      <span key={a.id} className={`block truncate px-1 text-xs ${STATUS_CLS[a.status]}`} style={team.length > 1 ? { borderLeftColor: couleur[a.staff_id], borderLeftWidth: 3 } : undefined}>{a.start_time} {a.customer_name}</span>
                    ))}
                    {list.length > 3 && <span className="block px-1 text-xs text-muted">+{list.length - 3}</span>}
                  </span>
                  {list.length > 0 && <span className="mt-1 block text-xs text-muted md:hidden">{list.length} RDV</span>}
                </Link>
              );
            })}
          </div>
        </Card>
      ) : (
        <TimeGrid days={days} byDay={byDay} today={today} nowMin={toMin(nowTimeIn(session.organization!.timezone))} couleur={team.length > 1 ? couleur : undefined} busy={busy} names={Object.fromEntries(team.map((m) => [m.user_id, m.name]))} />
      )}
    </main>
  );
}
