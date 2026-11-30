import { NextResponse, type NextRequest } from "next/server";
import { cookies } from "next/headers";
import { createClient } from "@/lib/supabase/server";

// Bouton « Voir la démo » : connecte le visiteur au compte de démonstration (Plomberie Martin), en lecture seule.
// Le mot de passe reste sur le serveur (variables DEMO_EMAIL et DEMO_PASSWORD de Vercel), le visiteur ne le voit jamais.
export async function GET(req: NextRequest) {
  const fail = () => NextResponse.redirect(new URL(`/connexion?erreur=${encodeURIComponent("La démo n’est pas disponible pour le moment.")}`, req.url));
  const email = process.env.DEMO_EMAIL, password = process.env.DEMO_PASSWORD;
  if (!email || !password) return fail();
  const sb = await createClient();
  const { error } = await sb.auth.signInWithPassword({ email, password });
  if (error) return fail();
  // La base refuse ensuite toute modification venant de cette session. Si le marquage échoue, on ne laisse pas la session ouverte.
  const { error: mark } = await sb.rpc("demo_mark_session");
  if (mark) { await sb.auth.signOut({ scope: "local" }); return fail(); }
  (await cookies()).set("flo-demo", "1", { httpOnly: true, sameSite: "lax", secure: true, path: "/", maxAge: 60 * 60 * 24 * 7 });
  return NextResponse.redirect(new URL("/", req.url));
}
