"use server";
import { redirect } from "next/navigation";
import { createClient } from "@/lib/supabase/server";
import { go, isUuid, str } from "@/lib/form";

// Le client annule son rendez-vous (lien reçu par SMS), et choisit éventuellement un autre créneau.
export async function changeRdv(fd: FormData) {
  const token = str(fd, "token", 12);
  if (!/^[0-9a-f]{12}$/.test(token)) redirect("/");
  const sb = await createClient();
  const { data: info } = await sb.rpc("client_appointment", { p_token: token });
  const { data: ok } = await sb.rpc("client_cancel", { p_token: token });
  if (!ok) go(`/rdv/${token}`, "erreur", "Ce rendez-vous ne peut plus être modifié en ligne : appelez directement l’entreprise.");
  const r = info as { slug: string; service_id: string | null } | null;
  if (fd.get("move") === "1" && r?.slug) redirect(`/r/${r.slug}${r.service_id && isUuid(r.service_id) ? `?service=${r.service_id}` : ""}`);
  go(`/rdv/${token}`, "info", "Votre rendez-vous est annulé. Merci d’avoir prévenu !");
}
