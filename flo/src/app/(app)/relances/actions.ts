"use server";
import { redirect } from "next/navigation";
import { go, isUuid, str } from "@/lib/form";
import { createClient, getSession } from "@/lib/supabase/server";

// Devis réglé par l'artisan (accepté, refusé, relancé de vive voix…) : il sort de la liste « Devis sans réponse ».
export async function closeQuote(fd: FormData) {
  if (!(await getSession())?.organization) redirect("/connexion");
  const id = str(fd, "id", 40);
  if (!isUuid(id)) go("/relances", "erreur", "Devis introuvable.");
  const sb = await createClient();
  const { error } = await sb.from("quotes_sent").update({ closed_at: new Date().toISOString() }).eq("id", id);
  if (error) go("/relances", "erreur", "Impossible de mettre à jour ce devis, réessayez.");
  go("/relances", "info", "Devis réglé : il ne sera plus proposé à la relance.");
}
