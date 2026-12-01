// Usage : node scripts/test-notify.mjs — numéros, liens WhatsApp et textes des SMS envoyés aux clients.
import assert from "node:assert/strict";
import { register } from "node:module";
// Le code de l'app importe sans extension (« ./dates ») : on ajoute « .ts » pour Node (comme test-import.mjs).
register("data:text/javascript," + encodeURIComponent(`export async function resolve(s, c, next) {
  try { return await next(s, c); } catch (e) { return next(s + ".ts", c); } }`));
const { intlPhone, smsNumber, whatsappLink, gsm, smsTexts } = await import("../src/lib/notify.ts");

// Numéros
assert.equal(intlPhone("06 12 34 56 78"), "33612345678");
assert.equal(intlPhone("+33 6 12 34 56 78"), "33612345678");
assert.equal(intlPhone("0033612345678"), "33612345678");
assert.equal(intlPhone("05 56 40 41 28"), "33556404128");
assert.equal(intlPhone("+32 470 12 34 56"), "32470123456");
assert.equal(intlPhone("12 34"), null);
assert.equal(intlPhone(null), null);
// SMS : mobiles seulement, jamais les numéros de fiction de la démo
assert.equal(smsNumber("07 81 44 76 94"), "33781447694");
assert.equal(smsNumber("05 56 40 41 28"), null);
assert.equal(smsNumber("06 39 98 00 12"), null);
assert.equal(smsNumber("+32 470 12 34 56"), "32470123456");
// WhatsApp
assert.equal(whatsappLink("06 12 34 56 78", "Bonjour à vous"), "https://wa.me/33612345678?text=Bonjour%20%C3%A0%20vous");
assert.equal(whatsappLink("n/a"), null);

// Textes : caractères simples (160 signes par SMS), heure lisible, jour en toutes lettres
assert.equal(gsm("L’empêchement « vite » – côté"), `L'empechement " vite " - coté`); // é est un caractère simple, ê non
const r = { org: "Plomberie Martin", orgPhone: "06 12 34 56 78", day: "2026-12-01", time: "09:00", service: "Dépannage fuite" };
const rappel = gsm(smsTexts.rappel(r));
assert.equal(rappel, "Rappel Plomberie Martin : rendez-vous demain, mardi 1 décembre, à 9h00 (Dépannage fuite). Un empechement ? Appelez le 06 12 34 56 78.");
assert.ok(rappel.length <= 160, `rappel trop long : ${rappel.length}`);
assert.ok(!/[’êâîôû]/.test(rappel));
assert.equal(smsTexts.confirme({ ...r, orgPhone: null, service: null }), "Plomberie Martin : votre rendez-vous du mardi 1 décembre à 9h00 est confirmé.");
assert.match(smsTexts.refuse(r, "https://flo.example/r/martin"), /n'est plus disponible\. Choisissez-en un autre ici : https:\/\/flo\.example\/r\/martin$/);
assert.ok(gsm(smsTexts.confirme(r)).length <= 160);
// Lien « annuler ou déplacer » : remplace le téléphone, et le rappel tient en un SMS avec un domaine court
const rappelLien = gsm(smsTexts.rappel(r, "https://getflo.eu/rdv/0123456789ab"));
assert.ok(rappelLien.endsWith("Annuler ou déplacer : https://getflo.eu/rdv/0123456789ab") && !rappelLien.includes("Appelez"));
assert.ok(rappelLien.length <= 160, `rappel avec lien trop long : ${rappelLien.length}`);
assert.equal(smsTexts.avis("Plomberie Martin", "https://g.page/r/x/review", "Léa"), "Merci Léa d'avoir fait appel à Plomberie Martin ! Votre avis nous aide beaucoup : https://g.page/r/x/review");
assert.equal(gsm(smsTexts.entretien("Plomberie Martin", "Entretien chaudière", "2025-12-10", "https://getflo.eu/r/martin")),
  "Plomberie Martin : votre prochain entretien chaudière est à prévoir (dernier passage : décembre 2025). Réservez votre créneau : https://getflo.eu/r/martin");
console.log("OK : SMS et WhatsApp vérifiés");
