"""Rapproche le fichier de stock d'un fournisseur et l'export d'inventaire Shopify, puis prépare le CSV à importer.

Ce fichier ne contient que la logique (aucune interface) : on peut le tester et le réutiliser tel quel.
"""
import io
import re
from dataclasses import dataclass, field

import pandas as pd

# ---------- Configuration du fournisseur : c'est la partie à adapter pour chaque client ----------
COL_REF_FOURNISSEUR = 'Référence'
COL_QTE_FOURNISSEUR = 'Quantité'

# ---------- Colonnes de l'export Shopify « All states » (doc : Exporting and importing inventory with a CSV file) ----------
COL_SKU = 'SKU'
COL_EMPLACEMENT = 'Location'
COL_ACTUEL = 'On hand (current)'  # stock au moment de l'export : Shopify s'en sert pour refuser un import périmé
COL_NOUVEAU = 'On hand (new)'     # vide = ne pas toucher ; c'est la seule colonne que l'outil remplit

# Alerte « grosse variation » : stock divisé ou multiplié par au moins 5, avec au moins 10 unités d'écart
ALERTE_RAPPORT, ALERTE_ECART = 5, 10


@dataclass
class Resultat:
    changements: list = field(default_factory=list)  # {'sku', 'produit', 'actuel', 'nouveau', 'alerte', 'ligne'}
    exclus: list = field(default_factory=list)       # {'reference', 'raison'}
    absents: list = field(default_factory=list)      # SKU de la boutique absents du fichier fournisseur
    inconnus: list = field(default_factory=list)     # références fournisseur absentes de la boutique
    inchanges: int = 0
    export: pd.DataFrame = None  # l'export Shopify d'origine, pour fabriquer le CSV final


def lire_tableau(fichier, nom):
    """Lit un Excel ou un CSV en gardant TOUT en texte (sinon « 00451 » deviendrait 451).

    La ligne des titres est la première qui a au moins 2 cases remplies : les lignes de titre du type
    « Stock au 07/12 » au-dessus du tableau sont donc ignorées.
    """
    if nom.lower().endswith('.xlsx'):
        brut = pd.read_excel(fichier, dtype=str, keep_default_na=False, header=None)
    else:  # sep=None : pandas devine le séparateur (« , » ou « ; » selon le logiciel qui a créé le fichier)
        brut = pd.read_csv(fichier, dtype=str, keep_default_na=False, sep=None, engine='python', encoding='utf-8-sig', header=None)
    remplies = (brut.apply(lambda col: col.str.strip()) != '').sum(axis=1)
    if not (remplies >= 2).any():
        raise ValueError(f'{nom} : aucun tableau trouvé (il faut au moins deux colonnes).')
    entete = int((remplies >= 2).idxmax())
    df = brut.iloc[entete + 1:].reset_index(drop=True)
    df.columns = [str(v).strip() or f'Colonne {j + 1}' for j, v in enumerate(brut.iloc[entete])]
    return df[(df.apply(lambda col: col.str.strip()) != '').any(axis=1)].reset_index(drop=True)  # sans lignes vides


def emplacements(shopify):
    return sorted({e.strip() for e in shopify.get(COL_EMPLACEMENT, pd.Series(dtype=str)) if e.strip()})


MOTS_REF = ('référence', 'reference', 'réf', 'ref', 'sku', 'code', 'article', 'ean')
MOTS_QTE = ('quantité', 'quantite', 'qté', 'qte', 'stock', 'qty', 'dispo')


def deviner_colonnes(df):
    """Propose la colonne référence et la colonne quantité d'après leur nom (le commerçant peut corriger)."""
    def trouver(mots):
        return next((c for m in mots for c in df.columns if m in c.lower()), None)
    return trouver(MOTS_REF), trouver(MOTS_QTE)


def verifier_colonnes(df, colonnes, quel_fichier):
    manquantes = [c for c in colonnes if c not in df.columns]
    if manquantes:
        raise ValueError(f'{quel_fichier} : colonne(s) introuvable(s) : {", ".join(manquantes)}. '
                         f'Colonnes présentes : {", ".join(df.columns)}.')


def propre(colonne):
    """Référence telle qu'on l'affiche. Shopify écrit « '00451 » (apostrophe) pour qu'Excel garde les zéros."""
    return colonne.str.strip().str.removeprefix("'")


def cle(colonne):
    """Référence pour comparer : sans espaces et en majuscules, donc « ped-102 » = « PED-102 » = « PED -102 »."""
    return propre(colonne).str.replace(r'\s+', '', regex=True).str.upper()


def quantite(texte):
    """« 4 », « 4,0 », « 4.0 », « 1 200 » -> nombre entier ; tout le reste (texte, décimale, négatif) -> None."""
    t = re.sub(r'[\s\u00a0\u202f]', '', texte).replace(',', '.')  # espaces, y compris les insécables des Excel français
    m = re.fullmatch(r'(\d+)(\.0*)?', t)
    return int(m.group(1)) if m else None


def alerte(actuel, nouveau):
    if not re.fullmatch(r'-?\d+', actuel): return ''
    a = int(actuel)
    if abs(a - nouveau) < ALERTE_ECART: return ''
    if nouveau * ALERTE_RAPPORT <= a: return 'Forte baisse'
    if nouveau >= max(a, 1) * ALERTE_RAPPORT: return 'Forte hausse'
    return ''


def comparer(fournisseur, shopify, col_ref=COL_REF_FOURNISSEUR, col_qte=COL_QTE_FOURNISSEUR, emplacement=None):
    """Cœur de l'outil : décide, SKU par SKU, ce qui part dans le CSV et ce qui est écarté (avec la raison)."""
    verifier_colonnes(fournisseur, [col_ref, col_qte], 'Fichier fournisseur')
    if col_ref == col_qte:
        raise ValueError('Fichier fournisseur : la colonne référence et la colonne quantité doivent être différentes.')
    if 'Variant SKU' in shopify.columns and COL_SKU not in shopify.columns:
        raise ValueError('Ce fichier est l’export des PRODUITS Shopify. Il faut l’export de l’INVENTAIRE : '
                         'Produits › Inventaire › Exporter (option « All states »).')
    verifier_colonnes(shopify, [COL_SKU, COL_EMPLACEMENT, COL_ACTUEL, COL_NOUVEAU],
                      'Export Shopify (exportez avec l’option « All states »)')
    lieux = emplacements(shopify)
    if emplacement is not None:
        if emplacement not in lieux:
            raise ValueError(f'Emplacement « {emplacement} » absent de l’export Shopify ({", ".join(lieux)}).')
        shopify = shopify[shopify[COL_EMPLACEMENT].str.strip() == emplacement]  # les autres emplacements ne bougent pas
    elif len(lieux) > 1:
        raise ValueError(f'Export Shopify : plusieurs emplacements ({", ".join(lieux)}). '
                         'Choisissez celui que ce fournisseur alimente.')

    r = Resultat(export=shopify)

    # 1. Fichier fournisseur : une référence -> une quantité, sinon la ligne est exclue
    stock = {}
    refs, affichage = cle(fournisseur[col_ref]), propre(fournisseur[col_ref])
    doublons = set(refs[refs.duplicated(keep=False) & (refs != '')])
    ecartees = set()
    for i, (ref, nom, qte) in enumerate(zip(refs, affichage, fournisseur[col_qte].str.strip())):
        ligne = i + 2  # +1 pour l'en-tête, +1 car les tableurs comptent à partir de 1
        if not ref:
            r.exclus.append({'reference': f'(ligne {ligne})', 'raison': 'Référence vide dans le fichier fournisseur'})
        elif ref in doublons:
            lignes = [str(j + 2) for j, x in enumerate(refs) if x == ref]
            if ligne == int(lignes[0]):  # un seul message par référence en double
                r.exclus.append({'reference': nom, 'raison': f'Référence en double dans le fichier fournisseur (lignes {", ".join(lignes)})'})
            ecartees.add(ref)
        elif quantite(qte) is None:
            r.exclus.append({'reference': nom, 'raison': f'Quantité invalide « {qte} » (nombre entier positif attendu)'})
            ecartees.add(ref)
        else:
            stock[ref] = (quantite(qte), nom)

    # 2. Export Shopify : on parcourt chaque variante
    skus, noms = cle(shopify[COL_SKU]), propre(shopify[COL_SKU])
    doublons_shop = set(skus[skus.duplicated(keep=False) & (skus != '')])
    for idx, sku in skus.items():
        nom = noms[idx]
        if not sku or sku in ecartees:
            continue
        if sku in doublons_shop:
            if nom not in {e['reference'] for e in r.exclus}:
                r.exclus.append({'reference': nom, 'raison': 'SKU présent plusieurs fois dans l’export Shopify'})
            continue
        if sku not in stock:
            r.absents.append(nom)  # on ne met PAS le stock à zéro : on le signale seulement
            continue
        actuel = shopify.at[idx, COL_ACTUEL].strip()
        nouveau = stock[sku][0]
        if actuel != 'Not stocked' and not re.fullmatch(r'-?\d+', actuel):
            r.exclus.append({'reference': nom, 'raison': f'Stock actuel illisible dans l’export Shopify « {actuel} »'})
            continue
        if actuel == str(nouveau):
            r.inchanges += 1
            continue
        produit = shopify.at[idx, 'Title'] if 'Title' in shopify.columns else ''
        r.changements.append({'sku': nom, 'produit': produit, 'actuel': actuel, 'nouveau': nouveau,
                              'alerte': alerte(actuel, nouveau), 'ligne': idx})

    r.inconnus = [nom for ref, (_, nom) in stock.items() if ref not in set(skus)]
    return r


def fichier_csv(r, refuses=()):
    """CSV final : mêmes colonnes que l'export, seulement les changements gardés, « On hand (new) » rempli."""
    gardes = [c for c in r.changements if c['sku'] not in refuses]
    sortie = r.export.loc[[c['ligne'] for c in gardes]].copy()
    for c in gardes:
        sortie.at[c['ligne'], COL_NOUVEAU] = str(c['nouveau'])
    return sortie.to_csv(index=False).encode('utf-8')


def rapport_excel(r, refuses=()):
    """Tout le résultat dans un Excel lisible par le commerçant (et à renvoyer au fournisseur pour les erreurs)."""
    def detail(c):
        return f"{c['actuel']} → {c['nouveau']}" + (f" (⚠️ {c['alerte']})" if c['alerte'] else '')
    lignes = ([{'Référence': c['sku'], 'Produit': c['produit'],
                'Résultat': 'Refusé par le commerçant' if c['sku'] in refuses else 'Mise à jour', 'Détail': detail(c)}
               for c in r.changements]
              + [{'Référence': e['reference'], 'Produit': '', 'Résultat': 'Exclu', 'Détail': e['raison']} for e in r.exclus]
              + [{'Référence': s, 'Produit': '', 'Résultat': 'Absent du fichier fournisseur', 'Détail': 'Stock laissé tel quel'}
                 for s in r.absents]
              + [{'Référence': s, 'Produit': '', 'Résultat': 'Inconnu de la boutique', 'Détail': 'Ignoré'} for s in r.inconnus])
    sortie = io.BytesIO()
    with pd.ExcelWriter(sortie, engine='openpyxl') as excel:
        pd.DataFrame(lignes, columns=['Référence', 'Produit', 'Résultat', 'Détail']).to_excel(excel, sheet_name='Rapport', index=False)
        feuille = excel.sheets['Rapport']
        for ligne in feuille.iter_rows():
            for case in ligne:
                if case.data_type == 'f':  # « =... » venu d'un fichier : du texte, jamais une formule exécutée
                    case.data_type = 's'
        for col, largeur in zip('ABCD', (16, 28, 30, 70)):
            feuille.column_dimensions[col].width = largeur
    return sortie.getvalue()


def traiter(fichier_fournisseur, nom_fournisseur, fichier_shopify, **reglages):
    return comparer(lire_tableau(fichier_fournisseur, nom_fournisseur), lire_tableau(fichier_shopify, 'export.csv'), **reglages)
