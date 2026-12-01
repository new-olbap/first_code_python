import Link from "next/link";
import { headers } from "next/headers";
import Card from "@/components/Card";
import { Field, Notice, inputCls, primaryBtn, secondaryBtn } from "@/components/ui";
import { createClient, getSession } from "@/lib/supabase/server";
import CopyButton from "@/components/CopyButton";
import { iaProvider } from "@/lib/ia";
import { PROVIDERS } from "@/lib/imap";
import { mailReady, type Backfill } from "@/lib/mail-sync";
import { connectCalendar, connectMailbox, deleteMyAccount, disconnectCalendar, disconnectMailbox, resetCalendar, updateEmailAlias, updateOrganization, updateProfile, updateSlug } from "./actions";

// Mots qui font passer un e-mail dans Flo (filtre Gmail de l'artisan).
const FILTRE = "devis OR rendez-vous OR intervention OR dépannage OR fuite OR panne";

export default async function Parametres({ searchParams }: { searchParams: Promise<{ erreur?: string; info?: string }> }) {
  const session = (await getSession())!;
  const org = session.organization!;
  const canEdit = session.role !== "member";
  const sb = await createClient();
  const { data } = await sb.from("organizations").select("trade, address").eq("id", org.id).single();
  // Réglages des rendez-vous (migration 0014) : lus à part, pour que la page marche aussi avant la migration.
  const [{ data: rdv }, { data: me }] = await Promise.all([
    sb.from("organizations").select("phone, sms_reminders").eq("id", org.id).maybeSingle(),
    sb.from("profiles").select("morning_digest").eq("id", session.user.id).maybeSingle(),
  ]);
  const { data: avis } = await sb.from("organizations").select("google_review_url").eq("id", org.id).maybeSingle(); // migration 0015
  // Agenda existant connecté (migration 0017) : une erreur (table absente) cache la section.
  const ext = await sb.from("calendar_sources").select("url, last_sync, last_error, busy_count").eq("user_id", session.user.id).maybeSingle();
  const agendaExt = ext.error ? undefined : ext.data;
  // L'IA lit ma boîte mail (migration 0018 + IA_API_KEY et MAIL_SECRET_KEY sur Vercel) : sinon la section est cachée.
  const mb = mailReady() ? await sb.from("mail_accounts").select("email, backfill, last_error").eq("user_id", session.user.id).maybeSingle() : null;
  const boite = !mb || mb.error ? undefined : mb.data;
  const rattrapage = boite?.backfill as Backfill | null | undefined;
  // Adresse de réception : seulement une fois le domaine des e-mails réglé (variable FLO_EMAIL_DOMAIN sur Vercel, après la migration 0012).
  const domain = process.env.FLO_EMAIL_DOMAIN;
  const { data: mail } = domain ? await sb.from("organizations").select("email_alias, inbound_notice, inbound_notice_at").eq("id", org.id).single() : { data: null };
  const inbox = domain && mail?.email_alias ? `${mail.email_alias}@${domain}` : null;
  const notice = mail?.inbound_notice_at && Date.now() - new Date(mail.inbound_notice_at).getTime() < 7 * 864e5
    ? (mail.inbound_notice as { code: string | null; link: string | null }) : null;
  const h = await headers();
  const site = `${h.get("x-forwarded-proto") ?? "https"}://${h.get("host")}/r/`;
  const { data: token } = await sb.rpc("my_calendar_token");
  const feed = token ? `${h.get("x-forwarded-proto") ?? "https"}://${h.get("host")}/cal/${token}.ics` : null;
  const feedTeam = feed ? `${feed}?equipe=1` : null; // tous les rendez-vous de l'équipe (migration 0016)
  // Boutons d'abonnement pour un lien d'agenda : Google, iPhone/Mac (webcal:), copier (Outlook…).
  const Abonner = ({ url, main }: { url: string; main?: boolean }) => {
    const webcal = url.replace(/^https?:/, "webcal:");
    return (
      <div className="flex flex-wrap gap-2">
        <a className={main ? primaryBtn : secondaryBtn} href={`https://calendar.google.com/calendar/r?cid=${encodeURIComponent(webcal)}`} target="_blank" rel="noopener">Ajouter à Google Agenda</a>
        <a className={secondaryBtn} href={webcal}>Ajouter à l’iPhone / au Mac</a>
        <CopyButton text={url} label="Copier le lien (Outlook…)" />
      </div>
    );
  };

  return (
    <main className="space-y-5">
      <Card className="space-y-2">
        <h1 className="text-2xl font-bold">Paramètres</h1>
        <Notice {...await searchParams} />
      </Card>

      <Card className="space-y-4">
        <h2 className="text-lg font-semibold">Entreprise</h2>
        <form action={updateOrganization} className="space-y-4">
          <fieldset disabled={!canEdit} className="grid gap-4 sm:grid-cols-2">
            <Field label="Nom de l’entreprise" name="name" defaultValue={org.name} minLength={2} maxLength={120} required />
            <Field label="Métier" name="trade" defaultValue={data?.trade ?? ""} maxLength={80} placeholder="Plombier, électricien…" />
            <div className="sm:col-span-2"><Field label="Adresse" name="address" defaultValue={data?.address ?? ""} maxLength={300} /></div>
            {rdv && (<>
              <input type="hidden" name="rdv_options" value="1" />
              <Field label="Téléphone de l’entreprise (donné aux clients dans les SMS)" name="phone" type="tel" defaultValue={rdv.phone ?? ""} maxLength={30} autoComplete="tel" />
              <label className="flex items-start gap-2 self-end pb-2 text-sm">
                <input type="checkbox" name="sms_reminders" defaultChecked={rdv.sms_reminders} className="mt-0.5 h-4 w-4 shrink-0 accent-[var(--ink)]" />
                SMS automatiques aux clients : rappel la veille, demande d’avis, entretien annuel
              </label>
            </>)}
            {avis && (
              <div className="sm:col-span-2">
                <input type="hidden" name="avis_options" value="1" />
                <Field label="Lien pour laisser un avis Google (fiche Google › Demander des avis)" name="google_review_url" type="url" defaultValue={avis.google_review_url ?? ""} maxLength={300} placeholder="https://g.page/r/…/review" />
                <p className="mt-1 text-xs text-muted">Le soir de l’intervention, le client reçoit un SMS avec ce lien, une seule fois.</p>
              </div>
            )}
          </fieldset>
          {canEdit ? <button className={primaryBtn}>Enregistrer</button> : <p className="text-xs text-muted">Seuls le propriétaire et les administrateurs peuvent modifier l’entreprise.</p>}
        </form>
      </Card>

      {canEdit && (
        <Card className="space-y-4">
          <h2 className="text-lg font-semibold">Adresse de la page de réservation</h2>
          <form action={updateSlug} className="space-y-3">
            <label className="block text-sm font-medium" htmlFor="slug">Adresse</label>
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-sm text-muted">{site}</span>
              <input id="slug" name="slug" defaultValue={org.slug} required minLength={3} maxLength={60} className={`${inputCls} max-w-xs font-mono`} />
            </div>
            <p className="text-xs text-muted">Lettres, chiffres et tirets. Attention : l’ancien lien ne fonctionnera plus.</p>
            <button className={secondaryBtn}>Changer l’adresse</button>
          </form>
        </Card>
      )}

      {inbox && (
        <Card className="space-y-4">
          <h2 className="text-lg font-semibold">Recevoir les demandes par e-mail</h2>
          <p className="text-sm text-muted">
            Gardez votre adresse habituelle. Votre messagerie envoie une copie des demandes de devis à l’adresse ci-dessous,
            et elles arrivent toutes seules dans <Link href="/demandes" className="text-ink underline">Demandes</Link>, avec la fiche du client remplie.
          </p>
          <div className="flex flex-wrap items-center gap-3">
            <code className="bg-surface px-3 py-2 font-mono text-sm">{inbox}</code>
            <CopyButton text={inbox} label="Copier l’adresse" />
          </div>
          {notice && (
            <div className="space-y-2 border border-accent-2 p-4">
              <p className="text-sm font-semibold">Gmail demande de confirmer le transfert vers cette adresse.</p>
              {notice.code && <p className="text-sm">Code de confirmation : <strong className="font-mono text-base">{notice.code}</strong></p>}
              {notice.link && <a href={notice.link} target="_blank" rel="noopener noreferrer" className={primaryBtn}>Confirmer le transfert</a>}
            </div>
          )}
          <details className="border border-line">
            <summary className="cursor-pointer px-4 py-3 text-sm font-semibold">Comment faire dans Gmail (5 minutes, sur ordinateur)</summary>
            <ol className="list-decimal space-y-2 border-t border-line px-8 py-4 text-sm text-muted">
              <li>Dans Gmail, roue dentée › <strong className="text-ink">Voir tous les paramètres</strong> › onglet <strong className="text-ink">Transfert et POP/IMAP</strong>.</li>
              <li><strong className="text-ink">Ajouter une adresse de transfert</strong> : collez l’adresse ci-dessus, puis Suivant › Continuer › OK.</li>
              <li>Revenez sur cette page : le code de confirmation de Gmail s’affiche ici. Recopiez-le dans Gmail (ou cliquez sur « Confirmer le transfert »). Laissez « Désactiver le transfert » coché.</li>
              <li>Dans la barre de recherche de Gmail, cliquez sur l’icône des réglages › dans <strong className="text-ink">Contient les mots</strong>, collez les mots ci-dessous › <strong className="text-ink">Créer un filtre</strong>.</li>
              <li>Cochez <strong className="text-ink">Transférer à</strong>, choisissez l’adresse Flo, puis <strong className="text-ink">Créer un filtre</strong>.</li>
            </ol>
            <div className="flex flex-wrap items-center gap-3 border-t border-line px-4 py-3">
              <code className="bg-surface px-3 py-2 font-mono text-xs">{FILTRE}</code>
              <CopyButton text={FILTRE} label="Copier les mots" />
            </div>
            <p className="border-t border-line px-4 py-3 text-xs text-muted">Seuls les e-mails qui contiennent ces mots passent dans Flo ; les autres restent seulement dans votre boîte.</p>
          </details>
          {canEdit && (
            <form action={updateEmailAlias} className="flex flex-wrap items-end gap-2">
              <div><label className="block text-sm font-medium" htmlFor="alias">Changer le début de l’adresse</label>
                <input id="alias" name="alias" defaultValue={mail?.email_alias ?? ""} required minLength={3} maxLength={40} className={`${inputCls} mt-1 max-w-xs font-mono`} /></div>
              <button className={secondaryBtn}>Changer</button>
              <p className="w-full text-xs text-muted">Court et facile à dire : le nom de famille ou de l’entreprise. Pensez à mettre à jour le filtre de votre messagerie.</p>
            </form>
          )}
        </Card>
      )}

      {agendaExt !== undefined && (
        <Card className="space-y-4">
          <h2 className="text-lg font-semibold">Mon agenda existant</h2>
          <p className="text-sm text-muted">
            Vous avez déjà vos rendez-vous dans Google Agenda, l’iPhone ou Outlook ? Connectez-le : Flo ne proposera jamais en ligne un créneau
            où vous êtes déjà pris. Flo lit seulement les heures occupées, pas le contenu de vos rendez-vous.
          </p>
          {agendaExt ? (<>
            <p className="text-sm">
              {agendaExt.last_error ? <span className="text-accent-2">⚠ {agendaExt.last_error}</span>
                : agendaExt.last_sync ? <>✓ Connecté · {agendaExt.busy_count ?? 0} moment{(agendaExt.busy_count ?? 0) > 1 ? "s" : ""} occupé{(agendaExt.busy_count ?? 0) > 1 ? "s" : ""} dans les 2 prochains mois · relu {new Date(agendaExt.last_sync).toLocaleString("fr-FR", { timeZone: org.timezone, day: "numeric", month: "long", hour: "2-digit", minute: "2-digit" })}</>
                : "✓ Connecté · première lecture au prochain affichage de l’agenda."}
            </p>
            <form action={disconnectCalendar}><button className={`${secondaryBtn} text-xs`}>Déconnecter cet agenda</button></form>
          </>) : null}
          <form action={connectCalendar} className="space-y-2">
            <label className="block text-sm font-medium" htmlFor="ical">{agendaExt ? "Changer le lien" : "Lien secret de votre agenda (format iCal)"}</label>
            <div className="flex flex-wrap gap-2">
              <input id="ical" name="url" type="url" required maxLength={2000} placeholder="https://calendar.google.com/calendar/ical/…/basic.ics" className={`${inputCls} min-w-0 flex-1 font-mono text-xs`} />
              <button className={primaryBtn}>{agendaExt ? "Changer" : "Connecter"}</button>
            </div>
          </form>
          <details className="border border-line">
            <summary className="cursor-pointer px-4 py-3 text-sm font-semibold">Où trouver ce lien ?</summary>
            <div className="space-y-3 border-t border-line px-4 py-4 text-sm text-muted">
              <p><strong className="text-ink">Google Agenda</strong> (sur ordinateur) : roue dentée › Paramètres › à gauche, cliquez sur votre agenda › tout en bas, « Adresse secrète au format iCal » › copiez-la.</p>
              <p><strong className="text-ink">iPhone (iCloud)</strong> : app Calendrier › Calendriers › ⓘ à côté de votre agenda › activez « Calendrier public » › « Partager le lien » › copiez-le.</p>
              <p><strong className="text-ink">Outlook</strong> : Paramètres › Calendrier › Calendriers partagés › « Publier un calendrier » › choisissez « Peut afficher quand je suis occupé » › copiez le lien ICS.</p>
              <p className="text-xs">Ce lien est personnel : chacun connecte le sien, et vos collègues ne le voient pas.</p>
            </div>
          </details>
        </Card>
      )}

      {boite !== undefined && (
        <Card className="space-y-4">
          <h2 className="text-lg font-semibold">L’IA lit ma boîte mail</h2>
          <p className="text-sm text-muted">
            Flo lit vos e-mails et prépare tout : les demandes à traiter, les fiches clients, et les entretiens à prévoir retrouvés dans vos
            factures et attestations des 18 derniers mois. Ensuite, chaque nouvel e-mail est rangé tout seul. Flo ne garde pas vos e-mails,
            seulement ce qui en sort. Le texte des e-mails est analysé par {iaProvider()}.
          </p>
          {boite ? (<>
            <p className="text-sm">
              ✓ <strong>{boite.email}</strong>
              {rattrapage ? ` · rattrapage : ${rattrapage.done} / ${rattrapage.total} e-mails lus` : " · rattrapage pas encore lancé"}
            </p>
            {boite.last_error && <p className="text-sm text-accent-2">⚠ {boite.last_error}</p>}
            <div className="flex flex-wrap gap-2">
              <Link href="/parametres/boite-mail" className={primaryBtn}>
                {!rattrapage ? "Lancer le rattrapage" : rattrapage.done < rattrapage.total ? "Continuer le rattrapage" : "Voir le rattrapage"}
              </Link>
              <form action={disconnectMailbox}><button className={secondaryBtn}>Déconnecter</button></form>
            </div>
          </>) : (
            <form action={connectMailbox} className="space-y-3">
              <Field label="Adresse e-mail" name="email" type="email" required maxLength={254} defaultValue={session.user.email ?? ""} />
              <label className="block text-sm font-medium">
                Messagerie
                <select name="host" className={`${inputCls} mt-1`} defaultValue="">
                  <option value="">Trouver toute seule (Gmail, Orange, SFR, Free, Outlook…)</option>
                  {Object.entries(PROVIDERS).map(([n, h]) => <option key={h} value={h}>{n}</option>)}
                </select>
              </label>
              <Field label="Mot de passe d’application" name="password" type="password" required maxLength={200} autoComplete="off" />
              <button className={primaryBtn}>Connecter ma boîte mail</button>
            </form>
          )}
          <details className="border border-line">
            <summary className="cursor-pointer px-4 py-3 text-sm font-semibold">Créer un mot de passe d’application</summary>
            <div className="space-y-3 border-t border-line px-4 py-4 text-sm text-muted">
              <p>C’est un mot de passe spécial, juste pour Flo : votre vrai mot de passe reste secret, et vous pouvez l’effacer quand vous voulez.</p>
              <p><strong className="text-ink">Gmail</strong> : activez la validation en deux étapes, puis ouvrez myaccount.google.com/apppasswords › nom « Flo » › copiez les 16 lettres.</p>
              <p><strong className="text-ink">Outlook / Hotmail</strong> : account.microsoft.com › Sécurité › Options de sécurité avancées › Mots de passe d’application.</p>
              <p><strong className="text-ink">Yahoo, iCloud</strong> : réglages de sécurité du compte › « Mot de passe d’application » (ou « Mots de passe pour app »).</p>
              <p><strong className="text-ink">Orange, SFR, Free, La Poste, OVH</strong> : le mot de passe habituel de la messagerie suffit en général.</p>
            </div>
          </details>
        </Card>
      )}

      <Card className="space-y-4">
        <h2 className="text-lg font-semibold">Mes rendez-vous dans l’agenda de mon téléphone</h2>
        {feed && feedTeam ? (<>
          <p className="text-sm text-muted">
            Ajoutez ce lien une seule fois : vos rendez-vous FLO apparaissent ensuite dans Google Agenda, l’iPhone ou Outlook, et se mettent à jour tout seuls.
            On les consulte sur le téléphone, mais on les modifie toujours dans FLO.
          </p>
          <p className="text-sm font-semibold">Mes rendez-vous</p>
          <Abonner url={feed} main />
          <p className="pt-2 text-sm font-semibold">Tous les rendez-vous de l’équipe <span className="font-normal text-muted">(avec le prénom de chacun)</span></p>
          <Abonner url={feedTeam} />
          <p className="text-xs text-muted">
            Google relit le lien toutes les quelques heures, l’iPhone environ toutes les heures : un nouveau rendez-vous peut mettre un peu de temps à apparaître.
            Ce lien est personnel, ne le partagez pas : il donne accès à vos rendez-vous et aux coordonnées de vos clients.
          </p>
          <form action={resetCalendar}><button className={`${secondaryBtn} text-xs`}>Lien partagé par erreur ? En créer un nouveau</button></form>
        </>) : (
          <p className="text-sm text-muted">La synchronisation n’est pas encore disponible sur ce compte.</p>
        )}
      </Card>
      <Card className="space-y-4">
        <h2 className="text-lg font-semibold">Mon profil</h2>
        <form action={updateProfile} className="flex flex-wrap items-end gap-3">
          <div className="w-64"><Field label="Prénom" name="first_name" defaultValue={session.firstName} maxLength={80} required /></div>
          {me && (<>
            <input type="hidden" name="digest_options" value="1" />
            <label className="flex items-center gap-2 pb-3 text-sm">
              <input type="checkbox" name="morning_digest" defaultChecked={me.morning_digest} className="h-4 w-4 accent-[var(--ink)]" />
              Recevoir le point du matin par e-mail (mes rendez-vous du jour)
            </label>
          </>)}
          <button className={secondaryBtn}>Enregistrer</button>
        </form>
        <Link href="/nouveau-mot-de-passe" className="inline-block text-sm underline">Changer mon mot de passe</Link>
      </Card>
      <Card className="space-y-3">
        <h2 className="text-lg font-semibold">Supprimer mon compte</h2>
        <p className="text-sm text-muted">
          Si vous êtes seul dans l’entreprise, <strong className="text-ink">l’entreprise et toutes ses données</strong> (clients, rendez-vous, demandes) sont supprimées avec votre compte.
          Dans une équipe, seul votre compte est supprimé. Pensez à <a href="/clients/export" download className="underline">exporter vos clients</a> avant. C’est irréversible.
        </p>
        <form action={deleteMyAccount} className="flex flex-wrap items-end gap-3">
          <div className="w-64"><Field label="Tapez SUPPRIMER pour confirmer" name="confirm" autoComplete="off" required pattern="SUPPRIMER" /></div>
          <button className={`${secondaryBtn} border-accent-2 text-accent-2`}>Supprimer mon compte</button>
        </form>
      </Card>
      <p className="text-xs text-muted"><Link href="/mentions-legales" className="underline">Mentions légales</Link> · <Link href="/cgu" className="underline">Conditions d’utilisation</Link> · <Link href="/confidentialite" className="underline">Confidentialité</Link></p>
    </main>
  );
}
