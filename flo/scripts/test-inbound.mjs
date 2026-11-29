// Usage : node scripts/test-inbound.mjs — lecture des e-mails reçus sur l'adresse Flo (comme /api/inbound).
import assert from "node:assert/strict";
import { register } from "node:module";
import PostalMime from "postal-mime";
// Le code de l'app importe sans extension (« ./email ») : on ajoute « .ts » pour Node (comme test-import.mjs).
register("data:text/javascript," + encodeURIComponent(`export async function resolve(s, c, next) {
  try { return await next(s, c); } catch (e) { return next(s + ".ts", c); } }`));
const { readInbound, htmlToText } = await import("../src/lib/inbound.ts");
const read = async (raw) => { const m = await PostalMime.parse(raw); return readInbound({ from: m.from, subject: m.subject, text: m.text, html: m.html, messageId: m.messageId }); };

// 1. Demande de devis transférée par le filtre Gmail : expéditeur = le client, accents en quoted-printable
const devis = [
  "From: =?UTF-8?Q?Am=C3=A9lie_Roux?= <amelie.roux@exemple.fr>", "To: plomberie.martin@gmail.com",
  "Subject: =?UTF-8?Q?Devis_salle_de_bain?=", "Message-ID: <abc123@exemple.fr>", "MIME-Version: 1.0",
  "Content-Type: text/plain; charset=UTF-8", "Content-Transfer-Encoding: quoted-printable", "",
  "Bonjour,", "Je voudrais un devis pour r=C3=A9nover ma salle de bain.", "Joignable au 06 12 34 56 78.", "Am=C3=A9lie", "",
].join("\r\n");
let r = await read(devis);
assert.equal(r.kind, "request");
assert.equal(r.email, "amelie.roux@exemple.fr");
assert.equal(r.first, "Amélie"); assert.equal(r.last, "Roux");
assert.equal(r.phone, "06 12 34 56 78");
assert.equal(r.messageId, "<abc123@exemple.fr>");
assert.equal(r.alt, null);
assert.match(r.message, /^Objet : Devis salle de bain\n\nBonjour,\nJe voudrais un devis pour rénover/);

// 2. Transféré à la main par l'artisan (« Tr : ») : l'expéditeur d'origine est lu dans le texte
const tr = [
  "From: Thomas Martin <plomberie.martin@gmail.com>", "Subject: Tr: Fuite cuisine", "Content-Type: text/plain; charset=UTF-8", "",
  "---------- Forwarded message ---------", "De : Paul Durand <paul.durand@exemple.fr>", "Date: lun. 23 nov. 2026", "Subject: Fuite cuisine", "",
  "Bonjour, une fuite sous l'évier.", "",
].join("\r\n");
r = await read(tr);
assert.equal(r.email, "plomberie.martin@gmail.com");
assert.deepEqual(r.alt, { email: "paul.durand@exemple.fr", first: "Paul", last: "Durand" });
assert.match(r.message, /^Objet : Fuite cuisine\n/);

// 3. Mail seulement en HTML
const html = ["From: client@exemple.fr", "Subject: RDV", "Content-Type: text/html; charset=UTF-8", "",
  "<html><head><style>p{color:red}</style></head><body><p>Bonjour&nbsp;!</p><p>Dispo mardi ?<br>Merci &amp; bonne journ&eacute;e</p></body></html>", ""].join("\r\n");
r = await read(html);
assert.match(r.message, /Bonjour !\nDispo mardi \?\nMerci & bonne/);
assert.equal(r.last, "Client"); // pas de nom affiché : tiré de l'adresse

// 4. Confirmation du transfert Gmail : code et lien
const conf = ["From: Gmail Team <forwarding-noreply@google.com>", "Subject: (#987654321) Confirmation de transfert Gmail - Recevoir des e-mails de x@gmail.com",
  "Content-Type: text/plain; charset=UTF-8", "", "Pour confirmer, cliquez sur le lien :", "https://mail-settings.google.com/mail/vf-%5BANGjdJ9%5D-abc", "", "Code de confirmation : 987654321", ""].join("\r\n");
r = await read(conf);
assert.deepEqual(r, { kind: "notice", code: "987654321", link: "https://mail-settings.google.com/mail/vf-%5BANGjdJ9%5D-abc" });

assert.equal(htmlToText("<script>x</script>a<br/>b"), "a\nb");
console.log("OK : lecture des e-mails entrants vérifiée");
