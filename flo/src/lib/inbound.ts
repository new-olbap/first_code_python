// E-mail reçu sur l'adresse Flo d'une entreprise (ex. martin@getflo.eu) : ce qu'on garde pour créer la demande.
import { parseEmail } from "./email";

export type Mail = { from?: { name?: string; address?: string }; subject?: string; text?: string; html?: string; messageId?: string };
export type Inbound =
  | { kind: "notice"; code: string | null; link: string | null }
  | { kind: "request"; messageId: string | null; email: string | null; first: string | null; last: string | null;
      alt: { email: string | null; first: string | null; last: string | null } | null; phone: string | null; message: string };

// Expéditeur des e-mails « Confirmation du transfert Gmail » (code à recopier dans Gmail).
export const GMAIL_CONFIRM = "forwarding-noreply@google.com";

// Mail sans partie texte : HTML → texte lisible.
export function htmlToText(html: string) {
  return html.replace(/<(style|script|head)[\s\S]*?<\/\1>/gi, "")
    .replace(/<br\s*\/?>/gi, "\n").replace(/<\/(p|div|li|tr|h\d|blockquote)>/gi, "\n")
    .replace(/<[^>]+>/g, "")
    .replace(/&nbsp;/g, " ").replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&quot;/g, '"').replace(/&#39;|&apos;/g, "'").replace(/&amp;/g, "&")
    .replace(/[ \t]+\n/g, "\n").replace(/\n{3,}/g, "\n\n").trim();
}

export function readInbound(m: Mail): Inbound {
  const text = (m.text?.trim() ? m.text : htmlToText(m.html ?? "")).slice(0, 20000);
  const from = m.from?.address?.trim().toLowerCase() || null;
  if (from === GMAIL_CONFIRM) {
    const code = (m.subject?.match(/#(\d{6,12})/) ?? text.match(/\b(\d{8,12})\b/))?.[1] ?? null;
    const link = text.match(/https:\/\/(?:mail-settings|mail|isolated)\.google\.com\/[^\s"<>]+/)?.[0] ?? null;
    return { kind: "notice", code, link };
  }
  const sender = parseEmail(`De : ${(m.from?.name ?? "").replace(/[<>"]/g, "")} <${from ?? ""}>`);
  const body = parseEmail(text);
  // Transféré à la main : le texte cite l'expéditeur d'origine (« De : Paul <paul@…> »).
  const quoted = /^\s*(de|from)\s*:.*@/im.test(text);
  const subject = m.subject?.replace(/^\s*((tr|fwd?|re)\s*:\s*)+/i, "").trim();
  return {
    kind: "request",
    messageId: m.messageId?.slice(0, 300) || null,
    email: from, first: sender.first_name, last: sender.last_name,
    alt: quoted ? { email: body.email, first: body.first_name, last: body.last_name } : null,
    phone: body.phone,
    message: [subject && `Objet : ${subject}`, body.message].filter(Boolean).join("\n\n").slice(0, 5000),
  };
}
