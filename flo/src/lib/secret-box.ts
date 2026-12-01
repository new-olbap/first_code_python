// Chiffre le mot de passe de la boîte mail avant de l'enregistrer (AES-256-GCM).
// La clé (MAIL_SECRET_KEY, 32 octets en base64) reste dans Vercel : la base seule ne suffit pas à lire les mots de passe.
import { createCipheriv, createDecipheriv, randomBytes } from "node:crypto";

function key() {
  const k = Buffer.from(process.env.MAIL_SECRET_KEY ?? "", "base64");
  return k.length === 32 ? k : null;
}
export const canSeal = () => key() !== null;

export function seal(text: string) {
  const k = key();
  if (!k) throw new Error("MAIL_SECRET_KEY manquante");
  const iv = randomBytes(12), c = createCipheriv("aes-256-gcm", k, iv);
  const data = Buffer.concat([c.update(text, "utf8"), c.final()]);
  return ["v1", iv, c.getAuthTag(), data].map((x) => (typeof x === "string" ? x : x.toString("base64"))).join(".");
}

export function unseal(sealed: string) {
  const k = key(), [v, iv, tag, data] = sealed.split(".");
  if (!k || v !== "v1" || !data) throw new Error("mot de passe illisible");
  const d = createDecipheriv("aes-256-gcm", k, Buffer.from(iv, "base64"));
  d.setAuthTag(Buffer.from(tag, "base64"));
  return Buffer.concat([d.update(Buffer.from(data, "base64")), d.final()]).toString("utf8");
}
