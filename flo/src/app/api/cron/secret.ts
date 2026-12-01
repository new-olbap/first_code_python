// Les tâches automatiques de Vercel envoient « Authorization: Bearer <CRON_SECRET> » ; la base vérifie ce secret (cron_check).
export const cronSecret = (req: Request) => {
  const s = (req.headers.get("authorization") ?? "").replace(/^Bearer\s+/i, "");
  return /^[0-9a-f]{64}$/.test(s) ? s : null;
};
