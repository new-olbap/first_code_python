"use client";
import Link from "next/link";
import { useState } from "react";
import { primaryBtn, secondaryBtn } from "@/components/ui";
import { rattrapageEtape, type Progress } from "./actions";

// Relance les étapes du rattrapage tant qu'il reste des e-mails (la page doit rester ouverte).
export default function Rattrapage({ initial }: { initial: Progress | null }) {
  const [p, setP] = useState<Progress | null>(initial);
  const [busy, setBusy] = useState(false);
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
      setP((x) => ({ ...(x ?? { total: 0, done: 0, found: { clients: 0, demandes: 0, entretiens: 0 } }), error: "Connexion perdue : relancez pour continuer." }));
    }
    setBusy(false);
  }

  const pct = p && p.total ? Math.round((100 * p.done) / p.total) : 0;
  return (
    <div className="space-y-4">
      {p && (p.total > 0 || p.done > 0) && (
        <div className="space-y-2" aria-live="polite">
          <div className="h-2 w-full bg-line"><div className="h-2 bg-ink transition-all" style={{ width: `${pct}%` }} /></div>
          <p className="text-sm">{p.done} / {p.total} e-mails lus{fini ? " — terminé" : ""}</p>
          <ul className="grid gap-2 text-sm sm:grid-cols-3">
            <li className="border border-line px-3 py-2"><strong className="text-lg">{p.found.demandes}</strong><br />demande{p.found.demandes > 1 ? "s" : ""} à traiter</li>
            <li className="border border-line px-3 py-2"><strong className="text-lg">{p.found.clients}</strong><br />nouvelle{p.found.clients > 1 ? "s" : ""} fiche{p.found.clients > 1 ? "s" : ""} client</li>
            <li className="border border-line px-3 py-2"><strong className="text-lg">{p.found.entretiens}</strong><br />entretien{p.found.entretiens > 1 ? "s" : ""} retrouvé{p.found.entretiens > 1 ? "s" : ""}</li>
          </ul>
        </div>
      )}
      {p?.error && <p className="text-sm text-accent-2">⚠ {p.error}</p>}
      {busy ? (
        <p className="text-sm text-muted">Lecture en cours… Gardez cette page ouverte (quelques minutes pour une grosse boîte).</p>
      ) : fini ? (
        <div className="flex flex-wrap gap-2">
          <Link href="/demandes" className={primaryBtn}>Voir les demandes</Link>
          <Link href="/relances" className={secondaryBtn}>Entretiens à prévoir</Link>
          <Link href="/clients" className={secondaryBtn}>Clients</Link>
        </div>
      ) : (
        <button onClick={run} className={primaryBtn}>{p && p.done > 0 ? "Continuer le rattrapage" : "Lancer le rattrapage"}</button>
      )}
    </div>
  );
}
