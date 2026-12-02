import { ETIQUETTES } from './juge.js';

// Compteur et classement (Hall of Fame) de la soirée.
export function creerSoiree() {
  const par = Object.fromEntries(ETIQUETTES.map((e) => [e, 0]));
  let total = 0;
  let meilleurs = [];

  return {
    ajouter(p, j) {
      total++;
      par[j.etiquette] = (par[j.etiquette] || 0) + 1;
      const rang = ETIQUETTES.indexOf(j.etiquette);
      // Une seule place par personne : on garde son meilleur passage.
      const deja = meilleurs.find((m) => m.pseudo === p.pseudo);
      if (deja && deja.rang > rang) return;
      meilleurs = meilleurs.filter((m) => m.pseudo !== p.pseudo);
      meilleurs.push({ pseudo: p.pseudo, avatar: p.avatar, etiquette: j.etiquette, rang, n: total });
      // Meilleure étiquette d'abord ; à égalité, le plus récent.
      meilleurs.sort((a, b) => b.rang - a.rang || b.n - a.n);
      meilleurs = meilleurs.slice(0, 5);
    },
    etat: () => ({ total, par, hall: meilleurs }),
  };
}
