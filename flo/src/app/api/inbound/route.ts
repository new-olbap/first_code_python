import PostalMime from "postal-mime";
import { createClient } from "@/lib/supabase/server";
import { readInbound } from "@/lib/inbound";

// Reçoit les e-mails envoyés à <alias>@<domaine de Flo>, transmis par le Worker Cloudflare (cloudflare/email-worker.js).
// Le secret est vérifié par la base (inbound_org) : la clé de service de Supabase n'est jamais utilisée.
export async function POST(req: Request) {
  const secret = (req.headers.get("authorization") ?? "").replace(/^Bearer\s+/i, "");
  if (!/^[0-9a-f]{64}$/.test(secret)) return new Response("Non autorisé", { status: 401 });
  const to = (req.headers.get("x-flo-to") ?? "").trim().toLowerCase().slice(0, 320);
  if (!/^[a-z0-9][a-z0-9+.-]*@[a-z0-9.-]+$/.test(to)) return new Response("Destinataire invalide", { status: 400 });
  const raw = await req.arrayBuffer();
  if (raw.byteLength > 4_500_000) return new Response("Trop lourd", { status: 413 }); // limite de Vercel ; le Worker coupe avant

  let mail;
  try { mail = await PostalMime.parse(raw); } catch { return new Response("E-mail illisible", { status: 400 }); }
  const m = readInbound({ from: mail.from as { name?: string; address?: string } | undefined, subject: mail.subject, text: mail.text, html: mail.html, messageId: mail.messageId });

  const sb = await createClient();
  const { data, error } = m.kind === "notice"
    ? await sb.rpc("inbound_notice", { p_secret: secret, p_to: to, p_code: m.code, p_link: m.link })
    : await sb.rpc("inbound_email", {
        p_secret: secret, p_to: to, p_message_id: m.messageId, p_email: m.email, p_first: m.first, p_last: m.last,
        p_alt_email: m.alt?.email ?? null, p_alt_first: m.alt?.first ?? null, p_alt_last: m.alt?.last ?? null, p_phone: m.phone, p_message: m.message,
      });
  if (error) return new Response(error.code === "42501" ? "Non autorisé" : "Erreur", { status: error.code === "42501" ? 401 : 500 });
  if (data === "inconnu") return new Response("Adresse inconnue", { status: 404 });
  return new Response(String(data), { status: 200 });
}
