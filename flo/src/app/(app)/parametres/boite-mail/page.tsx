import Link from "next/link";
import Card from "@/components/Card";
import { Notice } from "@/components/ui";
import { createClient, getSession } from "@/lib/supabase/server";
import type { Backfill } from "@/lib/mail-sync";
import Rattrapage from "./Rattrapage";
import Trouvailles from "./Trouvailles";
import { refaireRattrapage } from "./actions";
import { secondaryBtn } from "@/components/ui";

export const metadata = { title: "Rattrapage de la boîte mail — Flo" };
export const maxDuration = 60; // chaque étape lit la boîte pendant 25 secondes au plus

export default async function BoiteMail({ searchParams }: { searchParams: Promise<{ erreur?: string; info?: string }> }) {
  const session = (await getSession())!;
  const sb = await createClient();
  const { data } = await sb.from("mail_accounts").select("email, backfill, last_error, created_at").eq("user_id", session.user.id).maybeSingle();
  const b = data?.backfill as Backfill | null | undefined;
  return (
    <main className="space-y-5">
      <Notice {...await searchParams} />
      <Card className="space-y-3">
        <h1 className="text-2xl font-bold">Rattrapage de la boîte mail</h1>
        {data ? (
          <>
            <p className="text-sm text-muted">
              Flo lit les e-mails de <strong className="text-ink">{data.email}</strong> des 18 derniers mois (reçus et envoyés) et prépare tout :
              les demandes encore sans réponse, les devis jamais relancés, les fiches clients, et les entretiens à prévoir retrouvés dans vos factures et attestations.
            </p>
            <Rattrapage initial={b ? { total: b.total, done: b.done, found: b.found, error: data.last_error ?? undefined } : null} />
          </>
        ) : (
          <p className="text-sm text-muted">Aucune boîte mail connectée. <Link href="/parametres" className="underline">Connectez-la dans Paramètres</Link>.</p>
        )}
      </Card>
      {b && b.total > 0 && b.done >= b.total && (<>
        <Trouvailles sb={sb} since={b.started_at ?? data!.created_at} />
        <form action={refaireRattrapage}><button className={`${secondaryBtn} text-sm`}>Refaire le rattrapage</button></form>
      </>)}
    </main>
  );
}
