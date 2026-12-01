import Link from "next/link";
import { TARIF, eur } from "@/lib/tarif";
export const metadata = { title: "Conditions d’utilisation — Flo" };
const A = ({ children }: { children: React.ReactNode }) => <mark>[À COMPLÉTER : {children}]</mark>;

export default function Cgu() {
  return (
    <>
      <h1>Conditions générales d’utilisation et de vente</h1>
      <p><A>modèle à faire valider par un professionnel du droit avant la commercialisation</A></p>
      <h2>1. Objet</h2>
      <p>Flo est un logiciel en ligne de gestion des rendez-vous destiné aux professionnels (artisans et entreprises de services) : agenda, fiches clients, prestations, réservation en ligne et demandes. Les présentes conditions régissent son utilisation.</p>
      <h2>2. Accès et compte</h2>
      <p>Le service est réservé aux professionnels. Chaque utilisateur est responsable de la confidentialité de son mot de passe et des actions effectuées depuis son compte. Le propriétaire d’un espace entreprise gère les accès de son équipe.</p>
      <h2>3. Prix, paiement et durée</h2>
      <p>Flo est vendu sous forme d’<strong>abonnement mensuel sans engagement</strong>, au prix de {eur(TARIF.mois)} par mois (offre de lancement : {eur(TARIF.lancement)} par mois pour les {TARIF.places} premiers clients, prix garanti tant que l’abonnement n’est pas interrompu). Pendant la période de lancement, l’accès est gratuit pour ces premiers clients ; le passage à l’abonnement payant ne se fait qu’avec leur accord, après un préavis d’au moins un mois. TVA non applicable, article 293 B du CGI. L’abonnement comprend toutes les fonctions du logiciel, l’installation, les mises à jour et l’assistance par e-mail ; les services dont l’éditeur paie l’usage à l’unité (par exemple l’envoi de SMS), s’ils sont proposés, pourront être facturés à part, avec l’accord préalable du client.</p>
      <p>Le paiement se fait chaque mois, d’avance, par virement ou prélèvement. L’accès est activé dès réception du premier paiement, et une facture est remise chaque mois. Le client peut résilier à tout moment par e-mail : l’abonnement s’arrête à la fin du mois payé, sans frais ni remboursement du mois en cours. L’accès peut être suspendu si un paiement n’est pas reçu 15 jours après son échéance, jusqu’à régularisation.</p>
      <p>L’éditeur peut faire évoluer le prix, en prévenant les clients au moins 2 mois à l’avance ; le prix de l’offre de lancement reste garanti. Si l’éditeur arrête le service, il prévient les clients au moins 3 mois à l’avance, pour leur laisser le temps d’exporter leurs données.</p>
      <h2>4. Données des clients du professionnel</h2>
      <p>Pour les données de ses propres clients (coordonnées, rendez-vous, demandes), le professionnel est <strong>responsable de traitement</strong> ; l’éditeur de Flo agit en tant que <strong>sous-traitant</strong> au sens de l’article 28 du RGPD et ne les utilise que pour fournir le service. Le professionnel s’engage à informer ses clients et à disposer d’une base légale. Voir la <Link href="/confidentialite" className="underline">politique de confidentialité</Link>.</p>
      <h2>5. Disponibilité et responsabilité</h2>
      <p>L’éditeur met en œuvre les moyens raisonnables pour assurer la disponibilité et la sécurité du service, sans garantie d’absence d’interruption. Sa responsabilité est limitée aux dommages directs et plafonnée aux sommes payées au cours des 12 derniers mois. <A>à valider</A></p>
      <h2>6. Fin du service et données</h2>
      <p>L’utilisateur peut exporter ses clients à tout moment et supprimer son compte depuis la page Paramètres. À la suppression, les données de l’entreprise sont effacées <A>délai éventuel de conservation des sauvegardes</A>.</p>
      <h2>7. Modification des conditions</h2>
      <p>Les utilisateurs sont informés de toute modification au moins 30 jours avant son entrée en vigueur.</p>
      <h2>8. Droit applicable</h2>
      <p>Les présentes conditions sont soumises au droit français. En cas de litige entre professionnels, compétence est attribuée aux tribunaux de <A>ville</A>.</p>
    </>
  );
}
