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

ENTIER = re.compile(r'\d+')


@dataclass
class Resultat:
    changements: list = field(default_factory=list)  # {'sku', 'produit', 'actuel', 'nouveau'}
    exclus: list = field(default_factory=list)       # {'reference', 'raison'}
    absents: list = field(default_factory=list)      # SKU de la boutique absents du fichier fournisseur
    inconnus: list = field(default_factory=list)     # références fournisseur absentes de la boutique
    inchanges: int = 0
    csv: bytes = b''


def lire_tableau(fichier, nom):
    """Lit un Excel ou un CSV en gardant TOUT en texte (sinon « 00451 » deviendrait 451)."""
    if nom.lower().endswith('.xlsx'):
        return pd.read_excel(fichier, dtype=str, keep_default_na=False)
    # sep=None : pandas devine le séparateur (« , » ou « ; » selon le logiciel qui a créé le fichier)
    return pd.read_csv(fichier, dtype=str, keep_default_na=False, sep=None, engine='python', encoding='utf-8-sig')


def verifier_colonnes(df, colonnes, quel_fichier):
    manquantes = [c for c in colonnes if c not in df.columns]
    if manquantes:
        raise ValueError(f'{quel_fichier} : colonne(s) introuvable(s) : {", ".join(manquantes)}. '
                         f'Colonnes présentes : {", ".join(df.columns)}.')


def reference(colonne):
    """Référence nettoyée pour la comparaison. Shopify écrit « '00451 » (apostrophe) pour qu'Excel garde les zéros ;
    on l'enlève seulement pour comparer : le CSV final garde la valeur d'origine de l'export."""
    return colonne.str.strip().str.removeprefix("'")


def comparer(fournisseur, shopify):
    """Cœur de l'outil : décide, SKU par SKU, ce qui part dans le CSV et ce qui est écarté (avec la raison)."""
    verifier_colonnes(fournisseur, [COL_REF_FOURNISSEUR, COL_QTE_FOURNISSEUR], 'Fichier fournisseur')
    if 'Variant SKU' in shopify.columns and COL_SKU not in shopify.columns:
        raise ValueError('Ce fichier est l’export des PRODUITS Shopify. Il faut l’export de l’INVENTAIRE : '
                         'Produits › Inventaire › Exporter (option « All states »).')
    verifier_colonnes(shopify, [COL_SKU, COL_EMPLACEMENT, COL_ACTUEL, COL_NOUVEAU],
                      'Export Shopify (exportez avec l’option « All states »)')
    emplacements = {e.strip() for e in shopify[COL_EMPLACEMENT] if e.strip()}
    if len(emplacements) > 1:
        raise ValueError(f'Export Shopify : plusieurs emplacements ({", ".join(sorted(emplacements))}). '
                         'Cette version gère un seul emplacement : exportez uniquement celui du fournisseur.')

    r = Resultat()

    # 1. Fichier fournisseur : une référence -> une quantité, sinon la ligne est exclue
    stock = {}
    refs = reference(fournisseur[COL_REF_FOURNISSEUR])
    doublons = set(refs[refs.duplicated(keep=False) & (refs != '')])
    for i, (ref, qte) in enumerate(zip(refs, fournisseur[COL_QTE_FOURNISSEUR].str.strip())):
        ligne = i + 2  # +1 pour l'en-tête, +1 car les tableurs comptent à partir de 1
        if not ref:
            r.exclus.append({'reference': f'(ligne {ligne})', 'raison': 'Référence vide dans le fichier fournisseur'})
        elif ref in doublons:
            lignes = [str(j + 2) for j, x in enumerate(refs) if x == ref]
            if ligne == int(lignes[0]):  # un seul message par référence en double
                r.exclus.append({'reference': ref, 'raison': f'Référence en double dans le fichier fournisseur (lignes {", ".join(lignes)})'})
        elif not ENTIER.fullmatch(qte):
            r.exclus.append({'reference': ref, 'raison': f'Quantité invalide « {qte} » (nombre entier positif attendu)'})
        else:
            stock[ref] = int(qte)
    ecartees = doublons | {e['reference'] for e in r.exclus}

    # 2. Export Shopify : on parcourt chaque variante
    skus = reference(shopify[COL_SKU])
    doublons_shop = set(skus[skus.duplicated(keep=False) & (skus != '')])
    a_exporter = []
    for idx, sku in skus.items():
        if not sku or sku in ecartees:
            continue
        if sku in doublons_shop:
            if sku not in {e['reference'] for e in r.exclus}:
                r.exclus.append({'reference': sku, 'raison': 'SKU présent plusieurs fois dans l’export Shopify'})
            continue
        if sku not in stock:
            r.absents.append(sku)  # on ne met PAS le stock à zéro : on le signale seulement
            continue
        actuel = shopify.at[idx, COL_ACTUEL].strip()
        nouveau = stock[sku]
        if actuel != 'Not stocked' and not re.fullmatch(r'-?\d+', actuel):
            r.exclus.append({'reference': sku, 'raison': f'Stock actuel illisible dans l’export Shopify « {actuel} »'})
            continue
        if actuel == str(nouveau):
            r.inchanges += 1
            continue
        produit = shopify.at[idx, 'Title'] if 'Title' in shopify.columns else ''
        r.changements.append({'sku': sku, 'produit': produit, 'actuel': actuel, 'nouveau': nouveau})
        a_exporter.append((idx, nouveau))

    r.inconnus = [ref for ref in stock if ref not in set(skus)]

    # 3. CSV final : mêmes colonnes que l'export, seulement les lignes à modifier, « On hand (new) » rempli
    sortie = shopify.loc[[idx for idx, _ in a_exporter]].copy()
    for idx, nouveau in a_exporter:
        sortie.at[idx, COL_NOUVEAU] = str(nouveau)
    r.csv = sortie.to_csv(index=False).encode('utf-8')
    return r


def rapport_excel(r):
    """Tout le résultat dans un Excel lisible par le commerçant (et à renvoyer au fournisseur pour les erreurs)."""
    lignes = ([{'Référence': c['sku'], 'Produit': c['produit'], 'Résultat': 'Mise à jour', 'Détail': f"{c['actuel']} → {c['nouveau']}"}
               for c in r.changements]
              + [{'Référence': e['reference'], 'Produit': '', 'Résultat': 'Exclu', 'Détail': e['raison']} for e in r.exclus]
              + [{'Référence': s, 'Produit': '', 'Résultat': 'Absent du fichier fournisseur', 'Détail': 'Stock laissé tel quel'}
                 for s in r.absents]
              + [{'Référence': s, 'Produit': '', 'Résultat': 'Inconnu de la boutique', 'Détail': 'Ignoré'} for s in r.inconnus])
    sortie = io.BytesIO()
    with pd.ExcelWriter(sortie, engine='openpyxl') as excel:
        pd.DataFrame(lignes, columns=['Référence', 'Produit', 'Résultat', 'Détail']).to_excel(excel, sheet_name='Rapport', index=False)
        feuille = excel.sheets['Rapport']
        for col, largeur in zip('ABCD', (16, 28, 30, 70)):
            feuille.column_dimensions[col].width = largeur
    return sortie.getvalue()


def traiter(fichier_fournisseur, nom_fournisseur, fichier_shopify):
    return comparer(lire_tableau(fichier_fournisseur, nom_fournisseur), lire_tableau(fichier_shopify, 'export.csv'))
