"use server";
import { redirect } from "next/navigation";
import { createClient, getSession } from "@/lib/supabase/server";
import { go, isEmail, isPhone, str } from "@/lib/form";
import { calendarUrl } from "@/lib/busy";
import { syncBusy } from "@/lib/busy-sync";
import { guessHost, imapError, knownHost, withMailbox } from "@/lib/imap";
import { mailReady } from "@/lib/mail-sync";
import { seal } from "@/lib/secret-box";

async function orgId() {
  const s = await getSession();
  if (!s?.organization) redirect("/connexion");
  if (s.role === "member") go("/parametres", "erreur", "Seuls le propriétaire et les administrateurs modifient l’entreprise.");
  return s.organization.id;
}

export async function updateOrganization(fd: FormData) {
  const id = await orgId();
  const name = str(fd, "name", 120);
  if (name.length < 2) go("/parametres", "erreur", "Indiquez le nom de l’entreprise.");
  const sb = await createClient();
  const phone = str(fd, "phone", 30);
  if (phone && !isPhone(phone)) go("/parametres", "erreur", "Numéro de téléphone invalide.");
  // Champs de la migration 0014, envoyés seulement quand la page les affiche.
  const rdv = fd.has("rdv_options") ? { phone: phone || null, sms_reminders: fd.get("sms_reminders") === "on" } : {};
  const review = str(fd, "google_review_url", 300);
  if (review && !/^https:\/\/\S{4,}$/.test(review)) go("/parametres", "erreur", "Le lien d’avis Google doit commencer par https://");
  const avis = fd.has("avis_options") ? { google_review_url: review || null } : {};
  const { data } = await sb.from("organizations").update({ name, trade: str(fd, "trade", 80) || null, address: str(fd, "address", 300) || null, ...rdv, ...avis }).eq("id", id).select("id");
  if (!data?.length) go("/parametres", "erreur", "Modification impossible.");
  go("/parametres", "info", "Entreprise mise à jour.");
}

export async function updateSlug(fd: FormData) {
  const id = await orgId();
  // Même règle que la base : minuscules, chiffres et tirets (3 à 60 caractères).
  const slug = str(fd, "slug", 60).toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "").replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "");
  if (!/^[a-z0-9][a-z0-9-]{1,58}[a-z0-9]$/.test(slug)) go("/parametres", "erreur", "Adresse invalide : 3 à 60 caractères, lettres, chiffres et tirets.");
  const sb = await createClient();
  const { data, error } = await sb.from("organizations").update({ slug }).eq("id", id).select("id");
  if (error?.code === "23505") go("/parametres", "erreur", "Cette adresse est déjà prise : choisissez-en une autre.");
  if (error || !data?.length) go("/parametres", "erreur", "Modification impossible.");
  go("/parametres", "info", "Adresse de réservation modifiée. Pensez à mettre à jour les liens déjà partagés.");
}

export async function updateEmailAlias(fd: FormData) {
  const id = await orgId();
  const alias = str(fd, "alias", 40).toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "").replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "");
  if (!/^[a-z0-9][a-z0-9-]{1,38}[a-z0-9]$/.test(alias)) go("/parametres", "erreur", "Adresse invalide : 3 à 40 caractères, lettres, chiffres et tirets.");
  const sb = await createClient();
  const { data, error } = await sb.from("organizations").update({ email_alias: alias }).eq("id", id).select("id");
  if (error?.code === "23505") go("/parametres", "erreur", "Cette adresse est déjà prise : choisissez-en une autre.");
  if (error?.code === "23514") go("/parametres", "erreur", "Cette adresse est réservée : choisissez-en une autre.");
  if (error || !data?.length) go("/parametres", "erreur", "Modification impossible.");
  go("/parametres", "info", "Adresse de réception modifiée. Mettez à jour le transfert dans votre messagerie.");
}

export async function updateProfile(fd: FormData) {
  const s = await getSession();
  if (!s) redirect("/connexion");
  const first = str(fd, "first_name", 80);
  if (!first) go("/parametres", "erreur", "Indiquez votre prénom.");
  const sb = await createClient();
  const digest = fd.has("digest_options") ? { morning_digest: fd.get("morning_digest") === "on" } : {};
  const { data } = await sb.from("profiles").update({ first_name: first, ...digest }).eq("id", s.user.id).select("id");
  if (!data?.length) go("/parametres", "erreur", "Modification impossible.");
  go("/parametres", "info", "Profil mis à jour.");
}

export async function deleteMyAccount(fd: FormData) {
  if (str(fd, "confirm") !== "SUPPRIMER") go("/parametres", "erreur", "Tapez SUPPRIMER en majuscules pour confirmer.");
  const sb = await createClient();
  const { error } = await sb.rpc("delete_my_account");
  if (error) go("/parametres", "erreur", error.code === "FL006" ? "Vous êtes la seule personne propriétaire de l’équipe : nommez d’abord un autre propriétaire (page Équipe)."
    : error.code === "FL007" ? "Vous avez des rendez-vous dans l’agenda : réattribuez-les à quelqu’un d’autre avant de supprimer votre compte."
    : "Suppression impossible, veuillez réessayer.");
  await sb.auth.signOut({ scope: "local" }); // le compte n'existe plus : on efface seulement la session de ce navigateur
  go("/connexion", "info", "Votre compte a été supprimé.");
}

export async function resetCalendar() {
  const sb = await createClient();
  const { error } = await sb.rpc("my_calendar_token", { p_reset: true });
  if (error) go("/parametres", "erreur", "Impossible de créer un nouveau lien, veuillez réessayer.");
  go("/parametres", "info", "Nouveau lien créé : l’ancien ne fonctionne plus. Ajoutez le nouveau dans l’agenda de votre téléphone.");
}

// Agenda existant (Google, iPhone, Outlook) : chacun connecte le sien ; il est lu tout de suite.
export async function connectCalendar(fd: FormData) {
  const s = await getSession();
  if (!s?.organization) redirect("/connexion");
  const url = calendarUrl(str(fd, "url", 2000));
  if (!url) go("/parametres", "erreur", "Lien non reconnu : collez l’adresse secrète iCal de Google Agenda, le lien public de l’iPhone ou le lien ICS d’Outlook.");
  const sb = await createClient();
  const { error } = await sb.from("calendar_sources").upsert({ organization_id: s.organization.id, user_id: s.user.id, url }, { onConflict: "organization_id,user_id" });
  if (error) go("/parametres", "erreur", "Connexion de l’agenda impossible, veuillez réessayer.");
  await syncBusy(sb, { org: s.organization.id });
  const { data } = await sb.from("calendar_sources").select("last_error, busy_count").eq("user_id", s.user.id).maybeSingle();
  if (data?.last_error) go("/parametres", "erreur", `Agenda enregistré, mais pas lu : ${data.last_error}`);
  go("/parametres", "info", data?.busy_count != null ? `Agenda connecté : ${data.busy_count} moment(s) occupé(s) trouvé(s) dans les 2 prochains mois.` : "Agenda connecté : il sera lu au prochain affichage de l’agenda.");
}

export async function disconnectCalendar() {
  const s = await getSession();
  if (!s?.organization) redirect("/connexion");
  const sb = await createClient();
  await sb.from("calendar_sources").delete().eq("user_id", s.user.id);
  go("/parametres", "info", "Agenda déconnecté : ses moments occupés ne sont plus pris en compte.");
}

// L'IA lit ma boîte mail : on vérifie d'abord que la messagerie accepte l'adresse et le mot de passe d'application.
export async function connectMailbox(fd: FormData) {
  const s = await getSession();
  if (!s?.organization) redirect("/connexion");
  if (!mailReady()) go("/parametres", "erreur", "La lecture des e-mails n’est pas encore activée sur Flo.");
  const email = str(fd, "email", 254).toLowerCase();
  const password = String(fd.get("password") ?? "").replace(/\s+/g, "").slice(0, 200); // Gmail affiche son code en 4 groupes
  const host = str(fd, "host", 100) || guessHost(email);
  if (!isEmail(email) || !password) go("/parametres", "erreur", "Indiquez l’adresse e-mail et le mot de passe d’application.");
  if (!host || !knownHost(host)) go("/parametres", "erreur", "Choisissez votre messagerie dans la liste.");
  try {
    await withMailbox({ host, email, password }, async () => {});
  } catch (e) {
    go("/parametres", "erreur", imapError(e));
  }
  const sb = await createClient();
  const { error } = await sb.from("mail_accounts").upsert(
    { organization_id: s.organization.id, user_id: s.user.id, email, host, secret: seal(password), last_error: null },
    { onConflict: "organization_id,user_id" },
  );
  if (error) go("/parametres", "erreur", "Connexion de la boîte impossible, veuillez réessayer.");
  go("/parametres/boite-mail", "info", "Boîte mail connectée. Lancez le rattrapage : Flo lit vos e-mails des 18 derniers mois.");
}

export async function disconnectMailbox() {
  const s = await getSession();
  if (!s?.organization) redirect("/connexion");
  const sb = await createClient();
  await sb.from("mail_accounts").delete().eq("user_id", s.user.id);
  go("/parametres", "info", "Boîte mail déconnectée : Flo ne la lit plus, et son mot de passe est effacé.");
}
