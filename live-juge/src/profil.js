// Lit la page publique d'un profil TikTok (bio + statistiques).
// shortcut: dépend du HTML de TikTok, peut casser s'ils changent leur site ; renvoie null au lieu de planter.
export async function lireProfil(pseudo) {
  try {
    const res = await fetch(`https://www.tiktok.com/@${encodeURIComponent(pseudo)}`, {
      headers: {
        'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36',
        'accept-language': 'fr-FR,fr;q=0.9',
      },
      signal: AbortSignal.timeout(8000),
    });
    return extraireProfil(await res.text());
  } catch {
    return null;
  }
}

export function extraireProfil(html) {
  const m = html.match(/<script id="__UNIVERSAL_DATA_FOR_REHYDRATION__"[^>]*>([\s\S]*?)<\/script>/);
  if (!m) return null;
  try {
    const info = JSON.parse(m[1]).__DEFAULT_SCOPE__?.['webapp.user-detail']?.userInfo;
    if (!info?.user) return null;
    const s = info.stats ?? {};
    return {
      bio: info.user.signature ?? '',
      avatar: info.user.avatarLarger ?? info.user.avatarMedium ?? '',
      abonnes: s.followerCount ?? 0,
      abonnements: s.followingCount ?? 0,
      likes: s.heartCount ?? 0,
      videos: s.videoCount ?? 0,
    };
  } catch {
    return null;
  }
}
