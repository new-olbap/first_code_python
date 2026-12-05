import Link from "next/link";
import Card from "@/components/Card";
import { fmt } from "@/lib/dates";
import type { createClient } from "@/lib/supabase/server";

type Sb = Awaited<ReturnType<typeof createClient>>;
type Who = { id: string; first_name: string | null; last_name: string | null } | null;
type Row = { key: string; href: string; name: string; detail: string };

const nom = (c: Who) => [c?.first_name, c?.last_name].filter(Boolean).join(" ") || "Client";
const jour = (d: string) => fmt(d.slice(0, 10), { day: "numeric", month: "long", year: "numeric" });
const euros = (c: number) => (c / 100).toLocaleString("fr-FR", { style: "currency", currency: "EUR" });

// Ce que le rattrapage a trouvé, nom par nom : chaque ligne mène à la fiche ou à la page où la traiter.
export default async function Trouvailles({ sb, since }: { sb: Sb; since: string }) {
  const [dem, dev, ent, cli] = await Promise.all([
    sb.from("requests").select("id, created_at, message, customer:customers(id, first_name, last_name)")
      .eq("source", "email").eq("status", "new").not("message_id", "is", null).order("created_at", { ascending: false }).limit(30),
    sb.from("quotes_sent").select("id, sent_on, subject, amount_cents, customer:customers(id, first_name, last_name)") // migration 0019
      .is("answered_at", null).is("closed_at", null).order("sent_on", { ascending: false }).limit(30),
    sb.from("past_jobs").select("id, done_on, customer:customers(id, first_name, last_name), service:services(name, repeat_months)")
      .order("done_on", { ascending: false }).limit(30),
    sb.from("customers").select("id, first_name, last_name, kind, phone, email").gte("created_at", since).order("created_at", { ascending: false }).limit(50),
  ]);
  const one = <T,>(x: T | T[]) => (Array.isArray(x) ? x[0] : x);
  const week = new Date(Date.now() - 7 * 864e5).toISOString().slice(0, 10);

  const sections: { title: string; empty: string; href: string; rows: Row[] }[] = [
    {
      title: "Demandes à traiter", empty: "Aucune demande sans réponse.", href: "/demandes",
      rows: (dem.data ?? []).map((r) => ({ key: r.id, href: "/demandes", name: nom(one(r.customer) as Who),
        detail: `${jour(r.created_at)} · ${(r.message ?? "Demande par e-mail").slice(0, 140)}` })),
    },
    ...(dev.error ? [] : [{
      title: "Devis sans réponse", empty: "Aucun devis en attente de réponse.", href: "/relances",
      rows: (dev.data ?? []).map((q) => ({ key: q.id, href: "/relances", name: nom(one(q.customer) as Who),
        detail: [`Envoyé le ${jour(q.sent_on)}`, q.subject, q.amount_cents != null && euros(q.amount_cents),
          q.sent_on > week ? "à relancer dans quelques jours" : "à relancer"].filter(Boolean).join(" · ") })),
    }]),
    {
      title: "Entretiens retrouvés", empty: "Aucun entretien trouvé dans les e-mails.", href: "/relances",
      rows: (ent.data ?? []).map((j) => {
        const s = one(j.service) as { name: string; repeat_months: number | null } | null, c = one(j.customer) as Who;
        const due = new Date(j.done_on); due.setMonth(due.getMonth() + (s?.repeat_months ?? 12));
        return { key: j.id, href: `/clients/${c?.id}`, name: nom(c),
          detail: `${s?.name ?? "Entretien"} · dernier passage le ${jour(j.done_on)} · à refaire le ${jour(due.toISOString())}` };
      }),
    },
    {
      title: "Nouvelles fiches clients", empty: "Aucune nouvelle fiche.", href: "/clients",
      rows: (cli.data ?? []).map((c) => ({ key: c.id, href: `/clients/${c.id}`, name: nom(c),
        detail: [c.kind === "client" ? "Client" : "Prospect", c.phone, c.email].filter(Boolean).join(" · ") })),
    },
  ];

  return (
    <Card className="space-y-5">
      <h2 className="text-lg font-semibold">Ce que Flo a trouvé</h2>
      {sections.map((s) => (
        <section key={s.title} className="space-y-2">
          <h3 className="flex items-center gap-2 font-semibold">
            {s.title}<span className="border border-line px-1.5 text-xs">{s.rows.length}</span>
            {s.rows.length > 0 && <Link href={s.href} className="ml-auto text-xs font-normal text-muted underline">Tout traiter</Link>}
          </h3>
          {s.rows.length === 0 ? <p className="text-sm text-muted">{s.empty}</p> : (
            <ul className="divide-y divide-line border border-line">
              {s.rows.map((r) => (
                <li key={r.key}>
                  <Link href={r.href} className="block px-3 py-2 hover:bg-surface">
                    <span className="font-medium">{r.name}</span>
                    <span className="block text-sm text-muted">{r.detail}</span>
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </section>
      ))}
    </Card>
  );
}
