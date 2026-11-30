import { Mail, MessageCircle, MessageSquare } from "lucide-react";
import CopyButton from "@/components/CopyButton";
import { primaryBtn, secondaryBtn } from "@/components/ui";
import { whatsappLink } from "@/lib/notify";

// Envoi d'un message déjà rédigé depuis la messagerie, les SMS ou WhatsApp de l'artisan (depuis son propre numéro).
export default function ReplyButtons({ email, phone, subject, text, verb = "Répondre" }: {
  email: string | null; phone: string | null; subject: string; text: string; verb?: string;
}) {
  const wa = whatsappLink(phone, text);
  return (
    <div className="flex flex-wrap gap-2 text-sm">
      {email && <a href={`mailto:${email}?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(text)}`} className={`${primaryBtn} flex items-center gap-2`}><Mail size={16} aria-hidden />{verb} par e-mail</a>}
      {phone && <a href={`sms:${phone.replace(/[^\d+]/g, "")}?body=${encodeURIComponent(text)}`} className={`${secondaryBtn} flex items-center gap-2`}><MessageSquare size={16} aria-hidden />{verb} par SMS</a>}
      {wa && <a href={wa} target="_blank" rel="noopener noreferrer" className={`${secondaryBtn} flex items-center gap-2`}><MessageCircle size={16} aria-hidden />{verb} sur WhatsApp</a>}
      <CopyButton text={text} label="Copier le message" />
    </div>
  );
}
