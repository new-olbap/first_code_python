// Usage : node scripts/test-busy.mjs — lecture d'un agenda iCal (Google, iPhone, Outlook) en créneaux occupés.
import assert from "node:assert/strict";
const { busyFromIcs, calendarUrl } = await import("../src/lib/busy.ts");

// Liens acceptés : seulement les agendas connus, en https (webcal:// est converti)
assert.equal(calendarUrl("https://calendar.google.com/calendar/ical/x%40gmail.com/private-abc/basic.ics"), "https://calendar.google.com/calendar/ical/x%40gmail.com/private-abc/basic.ics");
assert.equal(calendarUrl("webcal://p59-caldav.icloud.com/published/2/MTIz"), "https://p59-caldav.icloud.com/published/2/MTIz");
assert.equal(calendarUrl("https://outlook.office365.com/owa/calendar/a/b/reachcalendar.ics"), "https://outlook.office365.com/owa/calendar/a/b/reachcalendar.ics");
assert.equal(calendarUrl("http://calendar.google.com/x.ics"), null);
assert.equal(calendarUrl("https://evil.example/calendar.google.com.ics"), null);
assert.equal(calendarUrl("https://calendar.google.com.evil.example/x.ics"), null);
assert.equal(calendarUrl("https://user:pw@calendar.google.com/x.ics"), null);
assert.equal(calendarUrl("pas un lien"), null);

const ics = `BEGIN:VCALENDAR
VERSION:2.0
PRODID:-//Google Inc//Google Calendar 70.9054//EN
BEGIN:VTIMEZONE
TZID:Europe/Paris
BEGIN:DAYLIGHT
TZOFFSETFROM:+0100
TZOFFSETTO:+0200
TZNAME:CEST
DTSTART:19700329T020000
RRULE:FREQ=YEARLY;BYMONTH=3;BYDAY=-1SU
END:DAYLIGHT
BEGIN:STANDARD
TZOFFSETFROM:+0200
TZOFFSETTO:+0100
TZNAME:CET
DTSTART:19701025T030000
RRULE:FREQ=YEARLY;BYMONTH=10;BYDAY=-1SU
END:STANDARD
END:VTIMEZONE
BEGIN:VEVENT
UID:chantier-lundi
DTSTART;TZID=Europe/Paris:20261130T080000
DTEND;TZID=Europe/Paris:20261130T120000
RRULE:FREQ=WEEKLY;COUNT=4
EXDATE;TZID=Europe/Paris:20261207T080000
SUMMARY:Chantier Dupont
END:VEVENT
BEGIN:VEVENT
UID:chantier-lundi
RECURRENCE-ID;TZID=Europe/Paris:20261214T080000
DTSTART;TZID=Europe/Paris:20261214T140000
DTEND;TZID=Europe/Paris:20261214T170000
SUMMARY:Chantier Dupont (décalé)
END:VEVENT
BEGIN:VEVENT
UID:conges
DTSTART;VALUE=DATE:20261224
DTEND;VALUE=DATE:20261226
SUMMARY:Congés
END:VEVENT
BEGIN:VEVENT
UID:anniv
DTSTART;VALUE=DATE:20261203
DTEND;VALUE=DATE:20261204
TRANSP:TRANSPARENT
SUMMARY:Anniversaire
END:VEVENT
BEGIN:VEVENT
UID:abc-123@flo
DTSTART:20261202T090000Z
DTEND:20261202T100000Z
SUMMARY:Rendez-vous Flo
END:VEVENT
BEGIN:VEVENT
UID:sans-fuseau
DTSTART:20261204T100000
DTEND:20261204T110000
SUMMARY:Heure flottante
END:VEVENT
BEGIN:VEVENT
UID:annule
DTSTART:20261205T090000Z
DTEND:20261205T100000Z
STATUS:CANCELLED
END:VEVENT
END:VCALENDAR`.replace(/\n/g, "\r\n");

const b = busyFromIcs(ics, new Date("2026-11-29T00:00:00Z"), new Date("2027-01-31T00:00:00Z"), "Europe/Paris");
assert.deepEqual(b, [
  { start: "2026-11-30T07:00:00.000Z", end: "2026-11-30T11:00:00.000Z" }, // lundi 8 h–12 h (heure d'hiver : UTC+1)
  { start: "2026-12-04T09:00:00.000Z", end: "2026-12-04T10:00:00.000Z" }, // heure sans fuseau = heure de Paris
  { start: "2026-12-14T13:00:00.000Z", end: "2026-12-14T16:00:00.000Z" }, // la séance du 14 déplacée à 14 h–17 h
  { start: "2026-12-21T07:00:00.000Z", end: "2026-12-21T11:00:00.000Z" }, // 4e et dernière (le 7 est sautée)
  { start: "2026-12-23T23:00:00.000Z", end: "2026-12-25T23:00:00.000Z" }, // congés : 24 et 25 en entier
]);
// Fenêtre : seul ce qui la touche, coupé à ses bords
assert.deepEqual(busyFromIcs(ics, new Date("2026-11-30T09:00:00Z"), new Date("2026-12-01T00:00:00Z")), [{ start: "2026-11-30T09:00:00.000Z", end: "2026-11-30T11:00:00.000Z" }]);
console.log("OK : agenda existant (iCal) lu en créneaux occupés");
