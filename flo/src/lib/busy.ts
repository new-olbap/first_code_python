// Agenda existant de l'artisan (Google Agenda, iPhone, Outlook), lu par son lien iCal secret :
// on n'en garde que les moments occupés (pas les titres), pour ne pas proposer ces créneaux en ligne.
import ICAL from "ical.js";

export type Busy = { start: string; end: string }; // instants ISO (UTC)

// Seuls ces sites sont lus (le serveur ne va pas chercher n'importe quelle adresse donnée par un utilisateur).
const HOSTS = /^(calendar\.google\.com|p\d+-caldav\.icloud\.com|outlook\.(live|office365|office)\.com)$/;

// Lien collé par l'artisan → adresse https à lire, ou null s'il ne vient pas d'un agenda connu.
export function calendarUrl(raw: string) {
  const s = raw.trim().replace(/^webcals?:\/\//i, "https://");
  if (s.length > 2000) return null;
  try {
    const u = new URL(s);
    return u.protocol === "https:" && HOSTS.test(u.hostname) && !u.username && !u.password && !u.port ? u.toString() : null;
  } catch {
    return null;
  }
}

// Instant UTC de « jour + heure » dans un fuseau (pour les journées entières et les heures sans fuseau).
function zoned(y: number, mo: number, d: number, h: number, mi: number, s: number, tz: string) {
  const guess = Date.UTC(y, mo - 1, d, h, mi, s);
  const parts = Object.fromEntries(new Intl.DateTimeFormat("en-US", { timeZone: tz, hourCycle: "h23", year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", second: "2-digit" })
    .formatToParts(new Date(guess)).map((p) => [p.type, Number(p.value)]));
  const offset = Date.UTC(parts.year, parts.month - 1, parts.day, parts.hour, parts.minute, parts.second) - guess;
  return new Date(guess - offset);
}

function toDate(t: ICAL.Time, tz: string) {
  if (t.isDate) return zoned(t.year, t.month, t.day, 0, 0, 0, tz);
  const zone = t.zone?.tzid;
  if (!zone || zone === "floating") return zoned(t.year, t.month, t.day, t.hour, t.minute, t.second, tz);
  return t.toJSDate();
}

// Moments occupés entre from et to. Ignorés : événements « disponibles » (TRANSP:TRANSPARENT), annulés,
// et ceux de Flo lui-même (UID …@flo), au cas où l'agenda Flo aurait été ajouté dans cet agenda.
export function busyFromIcs(text: string, from: Date, to: Date, tz = "Europe/Paris"): Busy[] {
  const root = new ICAL.Component(ICAL.parse(text));
  for (const vtz of root.getAllSubcomponents("vtimezone")) ICAL.TimezoneService.register(vtz);
  const masters = new Map<string, ICAL.Event>(), exceptions: ICAL.Event[] = [];
  for (const c of root.getAllSubcomponents("vevent")) {
    const e = new ICAL.Event(c);
    if (e.isRecurrenceException()) exceptions.push(e); else masters.set(e.uid, e);
  }
  for (const ex of exceptions) masters.get(ex.uid)?.relateException(ex);

  const free = (c: ICAL.Component) => String(c.getFirstPropertyValue("transp") ?? "").toUpperCase() === "TRANSPARENT"
    || String(c.getFirstPropertyValue("status") ?? "").toUpperCase() === "CANCELLED";
  const out: Busy[] = [];
  const add = (s: ICAL.Time, e: ICAL.Time) => {
    const a = toDate(s, tz), b = toDate(e, tz);
    if (b > from && a < to && b > a) out.push({ start: (a < from ? from : a).toISOString(), end: (b > to ? to : b).toISOString() });
  };
  for (const ev of masters.values()) {
    if (!ev.startDate || String(ev.uid ?? "").endsWith("@flo")) continue;
    if (!ev.isRecurring()) {
      if (!free(ev.component)) add(ev.startDate, ev.endDate ?? ev.startDate);
      continue;
    }
    // shortcut: 5 000 répétitions au plus par événement (une répétition quotidienne depuis 13 ans) ; au-delà, la suite est ignorée.
    const it = ev.iterator();
    for (let n = 0, next = it.next(); next && n < 5000; n++, next = it.next()) {
      const d = ev.getOccurrenceDetails(next);
      if (toDate(d.startDate, tz) >= to) break;
      if (!free(d.item.component)) add(d.startDate, d.endDate);
    }
  }
  return out.sort((x, y) => x.start.localeCompare(y.start));
}
