// Messages envoyés aux clients (SMS) et aux artisans (e-mail), par Brevo.
// Sans BREVO_API_KEY (variable de Vercel), rien ne part : les fonctions d'envoi ne font rien et renvoient false.
import { fmt } from "./dates";

// Numéro au format international sans « + » (33612345678), ou null s'il n'est pas lisible.
export function intlPhone(p: string | null | undefined) {
  if (!p) return null;
  const plus = p.trim().startsWith("+"), d = p.replace(/\D/g, "");
  if (d.startsWith("00") && d.length > 9) return d.slice(2);
  if (plus && d.length > 8) return d;
  if (/^0[1-9]\d{8}$/.test(d)) return "33" + d.slice(1);
  return null;
}

// Peut recevoir un SMS : mobile français (06, 07) ou numéro étranger, hors numéros réservés aux fictions (ARCEP, utilisés par la démo).
export function smsNumber(p: string | null | undefined) {
  const n = intlPhone(p);
  return n && (!n.startsWith("33") || /^33[67]/.test(n)) && !n.startsWith("33639980") ? n : null;
}

// Lien WhatsApp vers ce numéro, avec le message déjà écrit.
export const whatsappLink = (p: string | null | undefined, text?: string) => {
  const n = intlPhone(p);
  return n ? `https://wa.me/${n}${text ? `?text=${encodeURIComponent(text)}` : ""}` : null;
};

// Un SMS en caractères simples tient en 160 signes ; un ’ ou un ê le ferait passer à 70 (et le coût double).
export const gsm = (t: string) => t.replace(/[’‘]/g, "'").replace(/[«»“”]/g, '"').replace(/[–—]/g, "-")
  .replace(/[âÂ]/g, "a").replace(/[êëÊË]/g, "e").replace(/[îïÎÏ]/g, "i").replace(/[ôÔ]/g, "o").replace(/[ûÛ]/g, "u").replace(/œ/g, "oe");

const heure = (t: string) => `${Number(t.slice(0, 2))}h${t.slice(3, 5)}`;
const jour = (iso: string) => fmt(iso, { weekday: "long", day: "numeric", month: "long" });

export type Rdv = { org: string; orgPhone?: string | null; day: string; time: string; service?: string | null };
const quoi = (r: Rdv) => (r.service ? ` (${r.service})` : "");
const appel = (r: Rdv) => (r.orgPhone ? ` Un empêchement ? Appelez le ${r.orgPhone}.` : "");

// lien : la page où le client annule ou déplace son rendez-vous (/rdv/<jeton>).
const changer = (r: Rdv, lien?: string) => (lien ? ` Annuler ou déplacer : ${lien}` : appel(r));
const mois = (iso: string) => fmt(iso, { month: "long", year: "numeric" });

export const smsTexts = {
  confirme: (r: Rdv, lien?: string) => `${r.org} : votre rendez-vous du ${jour(r.day)} à ${heure(r.time)}${quoi(r)} est confirmé.${changer(r, lien)}`,
  refuse: (r: Rdv, lien: string) => `${r.org} : le créneau du ${jour(r.day)} à ${heure(r.time)} n'est plus disponible. Choisissez-en un autre ici : ${lien}`,
  rappel: (r: Rdv, lien?: string) => `Rappel ${r.org} : rendez-vous demain, ${jour(r.day)}, à ${heure(r.time)}${quoi(r)}.${changer(r, lien)}`,
  avis: (org: string, url: string, prenom?: string | null) => `Merci${prenom ? ` ${prenom}` : ""} d'avoir fait appel à ${org} ! Votre avis nous aide beaucoup : ${url}`,
  entretien: (org: string, service: string, dernier: string, lien: string) =>
    `${org} : votre prochain ${service.charAt(0).toLowerCase()}${service.slice(1)} est à prévoir (dernier passage : ${mois(dernier)}). Réservez votre créneau : ${lien}`,
};

async function brevo(path: string, body: unknown) {
  const key = process.env.BREVO_API_KEY;
  if (!key) return false;
  try {
    const r = await fetch(`https://api.brevo.com/v3/${path}`, {
      method: "POST", headers: { "api-key": key, "content-type": "application/json", accept: "application/json" }, body: JSON.stringify(body),
    });
    return r.ok;
  } catch {
    return false;
  }
}

export async function sendSms(phone: string | null | undefined, text: string) {
  const to = smsNumber(phone);
  return to ? brevo("transactionalSMS/sms", { sender: process.env.SMS_SENDER || "FLO", recipient: to, content: gsm(text), type: "transactional" }) : false;
}

export async function sendMail(to: string, subject: string, text: string) {
  const from = process.env.MAIL_FROM; // ex. bonjour@getflo.eu, une adresse du domaine vérifié chez Brevo
  return from ? brevo("smtp/email", { sender: { name: "Flo", email: from }, to: [{ email: to }], subject, textContent: text }) : false;
}
