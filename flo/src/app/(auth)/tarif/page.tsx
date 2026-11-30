import Link from "next/link";
import { Check } from "lucide-react";
import { primaryBtn } from "@/components/ui";
import { CONTACT, TARIF, eur } from "@/lib/tarif";

export const metadata = { title: "Tarif — Flo" };

const INCLUS = [
  "Agenda jour, semaine et mois",
  "Fiches clients, import et export",
  "Page de réservation en ligne",
  "Équipe : membres illimités",
  "Toutes les mises à jour",
  "Données hébergées en Europe",
  "Installation avec vous",
  "Assistance par e-mail",
];

export default function Tarif() {
  const sujet = encodeURIComponent("Commande Flo — abonnement");
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Un abonnement simple</h1>
        <p className="mt-1 text-sm text-muted">Sans engagement : vous arrêtez quand vous voulez.</p>
      </div>

      <div className="border border-line p-5">
        <p className="text-xs font-semibold uppercase tracking-wider text-accent-2">Offre de lancement</p>
        <p className="mt-2 flex items-baseline gap-3">
          <span className="text-5xl font-black tracking-tight">{eur(TARIF.lancement)}</span>
          <span className="text-lg font-semibold">/ mois</span>
          <s className="text-lg text-muted">{eur(TARIF.mois)}</s>
        </p>
        <p className="mt-1 text-sm font-semibold">Gardé à vie pour les {TARIF.places} premiers artisans</p>
        <p className="mt-1 text-xs text-muted">Ensuite {eur(TARIF.mois)} par mois. TVA non applicable, art. 293 B du CGI.</p>
        <ul className="mt-5 space-y-2 text-sm">
          {INCLUS.map((t) => <li key={t} className="flex items-center gap-2"><Check size={16} aria-hidden className="text-accent-2" />{t}</li>)}
        </ul>
      </div>

      <a href={`mailto:${CONTACT}?subject=${sujet}`} className={`${primaryBtn} block w-full py-3 text-center`}>Commander</a>
      <p className="text-xs text-muted">Paiement chaque mois, par virement ou prélèvement, avec une facture. Votre accès est activé dès le premier paiement. Pour arrêter, un simple e-mail suffit : l’abonnement s’arrête à la fin du mois payé.</p>
      <p className="text-center text-sm"><Link href="/connexion" className="text-accent-ink hover:underline">Déjà client ? Se connecter</Link></p>
    </div>
  );
}
