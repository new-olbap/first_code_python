// Worker Cloudflare « Email » de Flo : à coller dans Cloudflare > Workers > (votre worker) > Modifier le code.
// Il reçoit chaque e-mail envoyé à <adresse>@<domaine de Flo> et le transmet à Flo, qui crée la demande.
// Variables du worker (Paramètres > Variables) : FLO_URL = https://<domaine de Flo>/api/inbound
//                                                FLO_SECRET = le secret lu dans Supabase (secret, type « Secret »).
export default {
  async email(message, env) {
    const raw = await new Response(message.raw).arrayBuffer();
    // shortcut: au-delà de 4 Mo (grosses pièces jointes), on coupe la fin ; le texte du mail est au début.
    const body = raw.byteLength > 4_000_000 ? raw.slice(0, 4_000_000) : raw;
    const res = await fetch(env.FLO_URL, {
      method: "POST",
      headers: { authorization: `Bearer ${env.FLO_SECRET}`, "x-flo-to": message.to, "content-type": "message/rfc822" },
      body,
    });
    if (res.status === 404) message.setReject("Adresse inconnue chez Flo");
    else if (!res.ok) throw new Error(`Flo a répondu ${res.status}`);
  },
};
