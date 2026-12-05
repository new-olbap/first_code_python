// Usage : node scripts/test-ia.mjs — l'IA qui lit la boîte mail : mot de passe chiffré, messagerie trouvée, réponse de l'IA vérifiée.
import assert from "node:assert/strict";
import { register } from "node:module";
import { randomBytes } from "node:crypto";
// Le code de l'app importe sans extension (« ./ia ») : on ajoute « .ts » pour Node (comme test-import.mjs).
register("data:text/javascript," + encodeURIComponent(`export async function resolve(s, c, next) {
  try { return await next(s, c); } catch (e) { return next(s + ".ts", c); } }`));

// 1. Mot de passe chiffré : relisible seulement avec la clé de Vercel
process.env.MAIL_SECRET_KEY = randomBytes(32).toString("base64");
const { seal, unseal, canSeal } = await import("../src/lib/secret-box.ts");
assert.ok(canSeal());
const sealed = seal("abcd efgh ijkl mnop");
assert.ok(!sealed.includes("abcd"), "mot de passe en clair dans la base");
assert.notEqual(seal("x"), seal("x"), "même chiffrement deux fois");
assert.equal(unseal(sealed), "abcd efgh ijkl mnop");
const [v, iv, tag, data] = sealed.split(".");
assert.throws(() => unseal([v, iv, tag, Buffer.from("modifié").toString("base64")].join(".")), "mot de passe modifié accepté");
process.env.MAIL_SECRET_KEY = randomBytes(32).toString("base64");
assert.throws(() => unseal(sealed), "autre clé acceptée");

// 2. Messagerie trouvée depuis l'adresse ; seuls les serveurs connus sont contactés
const { guessHost, knownHost } = await import("../src/lib/imap.ts");
assert.equal(guessHost("jean.dupont@gmail.com"), "imap.gmail.com");
assert.equal(guessHost("plombier@wanadoo.fr"), "imap.orange.fr");
assert.equal(guessHost("x@hotmail.fr"), "outlook.office365.com");
assert.equal(guessHost("contact@plomberie-martin.fr"), null);
assert.ok(knownHost("ssl0.ovh.net"));
assert.ok(!knownHost("169.254.169.254") && !knownHost("imap.gmail.com.evil.example"));

// 3. Message sans l'historique cité
const { trimMail, readIa, analyseMails, iaProvider } = await import("../src/lib/ia.ts");
assert.equal(trimMail("Bonjour, ma chaudière fuit depuis ce matin.\n\nLe 3 mars 2026 à 10:00, Plomberie Martin a écrit :\n> Bonjour…"),
  "Bonjour, ma chaudière fuit depuis ce matin.");
assert.equal(trimMail("x".repeat(5000)).length, 1500);

// 4. Réponse de l'IA : seulement les e-mails demandés, des champs propres
const mails = [
  { id: "INBOX:1", from: "Julie <julie@example.com>", to: "martin@gmail.com", date: "2026-11-28", subject: "Fuite", text: "Bonjour, fuite sous la chaudière." },
  { id: "Sent:7", from: "martin@gmail.com", to: "Paul <paul@example.com>", date: "2026-01-12", subject: "Facture", text: "Facture entretien chaudière." },
];
const out = readIa(JSON.stringify({ mails: [
  { id: "INBOX:1", type: "demande", prenom: "Julie", nom: "null", email: "Julie@Example.com", telephone: "06 12 34 56 78", adresse: "8 rue X",
    appareil: null, resume: "Fuite sous la chaudière.", a_repondre: true, entretien: false, date_intervention: null },
  { id: "Sent:7", type: "intervention", email: "paul@example.com", telephone: "appelez-moi", entretien: true, date_intervention: "2026-01-12", a_repondre: "oui" },
  { id: "INBOX:1", type: "autre" },                                   // en double : ignoré
  { id: "INBOX:99", type: "demande", email: "pirate@example.com" },    // e-mail jamais envoyé à l'IA : ignoré
  { id: "Sent:8", type: "intervention", date_intervention: "2999-01-01" },
] }), mails, "2026-12-01");
assert.equal(out.length, 2);
assert.deepEqual(out[0], { id: "INBOX:1", kind: "demande", first: "Julie", last: null, email: "julie@example.com", phone: "06 12 34 56 78",
  address: "8 rue X", appareil: null, resume: "Fuite sous la chaudière.", a_repondre: true, entretien: false, done_on: null, objet: null, amount_cents: null });
assert.equal(out[1].phone, null, "téléphone invalide gardé");
assert.equal(out[1].a_repondre, false, "« oui » pris pour true");
assert.equal(out[1].done_on, "2026-01-12");
assert.equal(readIa(JSON.stringify({ mails: [{ id: "INBOX:1", type: "intervention", date_intervention: "2027-05-01" }] }), mails, "2026-12-01")[0].done_on, null, "date future gardée");
// Devis envoyé : objet et montant (texte « 1 450,50 € » ou nombre) ; pas de montant pour une demande
const dv = readIa(JSON.stringify({ mails: [
  { id: "Sent:7", type: "devis", email: "paul@example.com", objet: "Remplacement chauffe-eau 200 L", montant: "1 450,50 €" },
  { id: "INBOX:1", type: "demande", montant: 99, objet: "x" },
] }), mails, "2026-12-01");
assert.equal(dv[0].kind, "devis");
assert.equal(dv[0].objet, "Remplacement chauffe-eau 200 L");
assert.equal(dv[0].amount_cents, 145050);
assert.equal(dv[1].amount_cents, null, "montant gardé pour une demande");
assert.equal(dv[1].objet, null);
assert.equal(readIa(JSON.stringify({ mails: [{ id: "Sent:7", type: "devis", montant: 980 }] }), mails)[0].amount_cents, 98000);
assert.equal(readIa(JSON.stringify({ mails: [{ id: "Sent:7", type: "devis", montant: -5 }] }), mails)[0].amount_cents, null);
assert.deepEqual(readIa("pas du JSON", mails), []);
assert.deepEqual(readIa('{"mails": "non"}', mails), []);

// 5. Appel à l'IA (DeepSeek par défaut ; Mistral par IA_API_URL) : bonne requête, texte coupé, erreurs lisibles
process.env.IA_API_KEY = "cle-de-test";
let sent;
globalThis.fetch = async (url, init) => {
  sent = { url, init, body: JSON.parse(init.body) };
  return new Response(JSON.stringify({ choices: [{ message: { content: JSON.stringify({ mails: [{ id: "INBOX:1", type: "demande", email: "julie@example.com", a_repondre: true }] }) } }] }));
};
const r = await analyseMails([{ ...mails[0], text: "y".repeat(9000) }], "Plomberie Martin");
assert.equal(sent.url, "https://api.deepseek.com/chat/completions");
assert.equal(sent.init.headers.authorization, "Bearer cle-de-test");
assert.equal(sent.body.model, "deepseek-flash");
assert.deepEqual(sent.body.response_format, { type: "json_object" });
assert.deepEqual(sent.body.thinking, { type: "disabled" });
assert.ok(sent.body.messages[0].content.includes("Plomberie Martin"), "nom de l'artisan absent de la consigne");
assert.equal(JSON.parse(sent.body.messages[1].content)[0].text.length, 1500, "e-mail envoyé en entier");
assert.equal(r[0].kind, "demande");
assert.equal(iaProvider(), "DeepSeek (Chine)");

process.env.IA_API_URL = "https://api.mistral.ai/v1/"; process.env.IA_MODEL = "mistral-small-latest";
await analyseMails([mails[0]], "Plomberie Martin");
assert.equal(sent.url, "https://api.mistral.ai/v1/chat/completions");
assert.equal(sent.body.model, "mistral-small-latest");
assert.equal(sent.body.thinking, undefined, "option propre à DeepSeek envoyée à Mistral");
assert.equal(iaProvider(), "Mistral AI (France)");

globalThis.fetch = async () => new Response("{}", { status: 402 });
await assert.rejects(analyseMails([mails[0]], "x"), /crédit/);
assert.deepEqual(await analyseMails([], "x"), []);

console.log("OK : IA de la boîte mail (chiffrement, messageries, réponses vérifiées)");
