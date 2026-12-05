"use client";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { primaryBtn } from "@/components/ui";
import { rattrapageEtape, type Progress } from "./actions";

// Relance les étapes du rattrapage tant qu'il reste des e-mails (la page doit rester ouverte).
export default function Rattrapage({ initial }: { initial: Progress | null }) {
  const [p, setP] = useState<Progress | null>(initial);
  const [busy, setBusy] = useState(false);
  const router = useRouter();
  const fini = !!p && p.total > 0 && p.done >= p.total;

  async function run() {
    setBusy(true);
    try {
      for (;;) {
        const r = await rattrapageEtape();
        setP(r);
        if (r.error || r.done >= r.total) break;
      }
    } catch {
      setP((x) => ({ ...(x ?? { total: 0, done: 0, found: { clients: 0, demandes: 0, entretiens: 0, devis: 0 } }), error: "Connexion perdue : relancez pour continuer." }));
    }
    setBusy(false);
    router.refresh(); // affiche la liste précise de ce qui a été trouvé (sous ce cadre)
  }

  const pct = p && p.total ? Math.round((100 * p.done) / p.total) : 0;
  return (
    <div className="space-y-4">
      {p && (p.total > 0 || p.done > 0) && (
        <div className="space-y-2" aria-live="polite">
          <div className="h-2 w-full bg-line"><div className="h-2 bg-ink transition-all" style={{ width: `${pct}%` }} /></div>
          <p className="text-sm">{p.done} / {p.total} e-mails lus{fini ? " — terminé" : ""}</p>
          {!fini && ( // à la fin, la liste précise s'affiche en dessous
            <ul className="grid grid-cols-2 gap-2 text-sm">
              {([["demandes", "demande(s) à traiter"], ["devis", "devis sans réponse"], ["entretiens", "entretien(s) retrouvé(s)"], ["clients", "nouvelle(s) fiche(s)"]] as const).map(([k, l]) => (
                <li key={k} className="border border-line px-3 py-2"><strong className="text-lg">{p.found[k] ?? 0}</strong><br />{l}</li>
              ))}
            </ul>
          )}
        </div>
      )}
      {p?.error && <p className="text-sm text-accent-2">⚠ {p.error}</p>}
      {busy ? (
        <p className="text-sm text-muted">Lecture en cours… Gardez cette page ouverte (quelques minutes pour une grosse boîte).</p>
      ) : fini ? null : (
        <button onClick={run} className={primaryBtn}>{p && p.done > 0 ? "Continuer le rattrapage" : "Lancer le rattrapage"}</button>
      )}
    </div>
  );
}
