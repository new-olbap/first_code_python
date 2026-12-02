// File d'attente des personnes à juger. Une personne n'y est qu'une fois à la fois.
export function creerFile() {
  const liste = [];
  const index = (id) => liste.findIndex((p) => p.id === id);

  return {
    ajouter(personne) {
      if (index(personne.id) === -1) liste.push({ ...personne, coins: 0 });
    },
    // 1 coin = 1 place gagnée : une rose (1) monte d'une place, une galaxie (1000) passe en tête.
    // Renvoie la place avant et après le cadeau (0 = en tête).
    cadeau(personne, coins) {
      if (index(personne.id) === -1) liste.push({ ...personne, coins: 0 });
      const avant = index(personne.id);
      const [p] = liste.splice(avant, 1);
      p.coins += coins;
      const apres = Math.max(0, avant - coins);
      liste.splice(apres, 0, p);
      return { avant, apres };
    },
    suivant: () => liste.shift(),
    apercu: (n = 10) => liste.slice(0, n),
  };
}
