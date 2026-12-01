import { test } from 'node:test';
import assert from 'node:assert/strict';
import { creerFile } from './file.js';
import { extraireProfil } from './profil.js';
import { indices } from './juge.js';

const ids = (f) => f.apercu().map((p) => p.id);

test('file : ajout sans doublon, cadeaux qui font monter', () => {
  const f = creerFile();
  for (const id of ['a', 'b', 'c', 'd']) f.ajouter({ id });
  f.ajouter({ id: 'a' });
  assert.deepEqual(ids(f), ['a', 'b', 'c', 'd']);

  f.cadeau({ id: 'd' }, 1); // rose : +1 place
  assert.deepEqual(ids(f), ['a', 'b', 'd', 'c']);

  f.cadeau({ id: 'c' }, 1000); // galaxie : en tête
  assert.deepEqual(ids(f), ['c', 'a', 'b', 'd']);
  assert.equal(f.apercu()[0].coins, 1000);

  f.cadeau({ id: 'z' }, 2); // nouveau venu avec cadeau : entre et monte
  assert.deepEqual(ids(f), ['c', 'a', 'z', 'b', 'd']);

  assert.equal(f.suivant().id, 'c');
});

test('profil : lecture du JSON de la page TikTok', () => {
  const data = { __DEFAULT_SCOPE__: { 'webapp.user-detail': { userInfo: {
    user: { signature: 'No pain no gain', avatarLarger: 'https://x/a.jpg' },
    stats: { followerCount: 12000, followingCount: 40, heartCount: 90000, videoCount: 3 },
  } } } };
  const html = `<script id="__UNIVERSAL_DATA_FOR_REHYDRATION__" type="application/json">${JSON.stringify(data)}</script>`;
  assert.deepEqual(extraireProfil(html), {
    bio: 'No pain no gain', avatar: 'https://x/a.jpg', abonnes: 12000, abonnements: 40, likes: 90000, videos: 3,
  });
  assert.equal(extraireProfil('<html>bloqué</html>'), null);
});

test('indices : prénom + département et xxx', () => {
  const base = { nom: '', suit: true, coins: 0 };
  assert.equal(indices({ ...base, pseudo: 'lucas13' }).style_prenom_departement, true);
  assert.equal(indices({ ...base, pseudo: 'enzo_974' }).style_prenom_departement, true);
  assert.equal(indices({ ...base, pseudo: 'zyx' }).style_prenom_departement, false);
  assert.equal(indices({ ...base, pseudo: 'xX_dark_Xx' }).contient_xxx, true);
});
