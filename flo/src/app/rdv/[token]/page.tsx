import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { Notice, buttonCls, secondaryBtn } from "@/components/ui";
import { fmt } from "@/lib/dates";
import { createClient } from "@/lib/supabase/server";
import { changeRdv } from "./actions";

export const metadata: Metadata = { title: "Mon rendez-vous", robots: { index: false } };

type Rdv = { org: string; org_phone: string | null; slug: string; service: string | null; day: string; time: string; status: "pending" | "confirmed" | "cancelled"; can_change: boolean };
const ETAT = { pending: "En attente de confirmation", confirmed: "Confirmé", cancelled: "Annulé" };

// Page du client (lien court reçu par SMS) : son rendez-vous, et de quoi l'annuler ou le déplacer.
export default async function MonRendezVous({ params, searchParams }: { params: Promise<{ token: string }>; searchParams: Promise<{ erreur?: string; info?: string }> }) {
  const { token } = await params;
  const sb = await createClient();
  const { data } = await sb.rpc("client_appointment", { p_token: token });
  if (!data) notFound();
  const r = data as Rdv;
  const Hidden = ({ move }: { move?: boolean }) => <><input type="hidden" name="token" value={token} />{move && <input type="hidden" name="move" value="1" />}</>;
  return (
    <main className="mx-auto max-w-lg space-y-6 px-4 py-10">
      <header>
        <p className="text-xs font-semibold uppercase tracking-widest text-muted">Mon rendez-vous</p>
        <h1 className="mt-1 text-4xl font-black tracking-tight">{r.org}</h1>
      </header>
      <Notice {...await searchParams} />
      <div className="space-y-1 border border-line bg-surface px-4 py-4">
        <p className="text-xs font-semibold uppercase tracking-wider text-muted">{ETAT[r.status]}</p>
        <p className="text-lg"><strong>{r.service ?? "Rendez-vous"}</strong></p>
        <p className={r.status === "cancelled" ? "text-muted line-through" : ""}>{fmt(r.day, { weekday: "long", day: "numeric", month: "long" })} à {r.time.replace(":", "h")}</p>
      </div>
      {r.can_change ? (
        <div className="space-y-3">
          <form action={changeRdv}><Hidden move /><button className={buttonCls}>Choisir un autre créneau</button></form>
          <form action={changeRdv}><Hidden /><button className={`${secondaryBtn} w-full py-3`}>Annuler mon rendez-vous</button></form>
          <p className="text-xs text-muted">Dans les deux cas, ce créneau est libéré et {r.org} est prévenu.</p>
        </div>
      ) : r.status === "cancelled" ? (
        <Link href={`/r/${r.slug}`} className={`${buttonCls} block text-center`}>Reprendre rendez-vous</Link>
      ) : (
        <p className="text-sm text-muted">Moins de 2 heures avant le rendez-vous, il ne peut plus être modifié en ligne{r.org_phone ? <> : appelez le <strong className="text-ink">{r.org_phone}</strong></> : ""}.</p>
      )}
      <footer className="border-t border-line pt-6 text-xs text-muted">
        Rendez-vous géré avec <strong className="text-ink">Flo</strong> · <Link href="/confidentialite" className="underline">Confidentialité</Link>
      </footer>
    </main>
  );
}
