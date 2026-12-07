"""Vérifie le traitement avec les fichiers de démo.  Lancer avec :  python -m pytest -q"""
import io
from pathlib import Path

import pandas as pd
import pytest

from traitement import alerte, comparer, fichier_csv, lire_tableau, quantite, rapport_excel, traiter

EX = Path(__file__).parent / 'exemples'


def demo():
    with open(EX / 'fournisseur.xlsx', 'rb') as f, open(EX / 'export_shopify.csv', 'rb') as s:
        return traiter(f, 'fournisseur.xlsx', s)


def lire_csv(octets):
    return pd.read_csv(io.BytesIO(octets), dtype=str, keep_default_na=False)


def test_seules_les_mises_a_jour_valides_sont_exportees():
    sortie = lire_csv(fichier_csv(demo()))
    assert dict(zip(sortie['SKU'], sortie['On hand (new)'])) == {
        'PED-102': '4', 'SEL-210': '0', '00451': '18', 'PNEU-28': '12', 'RUS-01': '1200'}
    # « On hand (current) » reste celui de l'export : Shopify s'en sert pour refuser un import périmé
    assert dict(zip(sortie['SKU'], sortie['On hand (current)'])) == {
        'PED-102': '12', 'SEL-210': '7', '00451': '20', 'PNEU-28': '120', 'RUS-01': '900'}


def test_changement_refuse_par_le_commercant():
    r = demo()
    sortie = lire_csv(fichier_csv(r, refuses={'PNEU-28'}))
    assert 'PNEU-28' not in set(sortie['SKU']) and len(sortie) == 4
    rapport = pd.read_excel(io.BytesIO(rapport_excel(r, refuses={'PNEU-28'})), dtype=str)
    assert rapport.set_index('Référence').loc['PNEU-28', 'Résultat'] == 'Refusé par le commerçant'


def test_colonnes_identiques_a_l_export():
    export = pd.read_csv(EX / 'export_shopify.csv', dtype=str, keep_default_na=False)
    assert list(lire_csv(fichier_csv(demo())).columns) == list(export.columns)


def test_cas_particuliers_signales():
    r = demo()
    assert {e['reference']: e['raison'].split(' (')[0].split(' «')[0] for e in r.exclus} == {
        'GAN-M': 'Référence en double dans le fichier fournisseur',
        'LAM-01': 'Quantité invalide'}
    assert r.absents == ['CHA-700-28']  # signalée, et surtout PAS mise à zéro
    assert r.inconnus == ['CAS-900']
    assert r.inchanges == 1
    assert [f"{c['sku']} | {c['actuel']} → {c['nouveau']}" for c in r.changements][0] == 'PED-102 | 12 → 4'
    assert {c['sku']: c['alerte'] for c in r.changements if c['alerte']} == {'PNEU-28': 'Forte baisse'}


def test_quantites_au_format_francais():
    assert [quantite(q) for q in ['4', '4,0', '4.0', '1 200', '1 200', ' 7 ']] == [4, 4, 4, 1200, 1200, 7]
    assert [quantite(q) for q in ['4,5', '-3', 'trois', '', '1.2.3']] == [None] * 5


def test_alerte_grosses_variations():
    assert alerte('120', 12) == 'Forte baisse'
    assert alerte('3', 40) == 'Forte hausse'
    assert alerte('7', 0) == ''      # écart < 10 : pas d'alerte
    assert alerte('12', 4) == ''     # divisé par 3 seulement
    assert alerte('Not stocked', 50) == ''


def test_rapport_excel_contient_tout():
    rapport = pd.read_excel(io.BytesIO(rapport_excel(demo())), dtype=str)
    assert dict(zip(rapport['Référence'], rapport['Résultat'])) == {
        'PED-102': 'Mise à jour', 'SEL-210': 'Mise à jour', '00451': 'Mise à jour', 'PNEU-28': 'Mise à jour',
        'RUS-01': 'Mise à jour', 'GAN-M': 'Exclu', 'LAM-01': 'Exclu',
        'CHA-700-28': 'Absent du fichier fournisseur', 'CAS-900': 'Inconnu de la boutique'}


def test_csv_fournisseur_point_virgule_et_zero_en_tete():
    fournisseur = lire_tableau(io.BytesIO('Référence;Quantité\n00451;3\n'.encode()), 'f.csv')
    shopify = pd.read_csv(EX / 'export_shopify.csv', dtype=str, keep_default_na=False)
    r = comparer(fournisseur, shopify)
    assert [(c['sku'], c['nouveau']) for c in r.changements] == [('00451', 3)]


def test_apostrophe_de_shopify_devant_le_sku():
    shopify = pd.read_csv(EX / 'export_shopify.csv', dtype=str, keep_default_na=False)
    shopify.loc[shopify['SKU'] == '00451', 'SKU'] = "'00451"  # comme dans les exports « CSV pour Excel »
    r = comparer(pd.DataFrame({'Référence': ['00451'], 'Quantité': ['18']}), shopify)
    assert [(c['sku'], c['nouveau']) for c in r.changements] == [('00451', 18)]
    assert list(lire_csv(fichier_csv(r))['SKU']) == ["'00451"]  # renvoyé à Shopify tel qu'il l'a écrit


def test_export_produits_au_lieu_de_l_inventaire():
    produits = pd.DataFrame({'Handle': ['bidon-test'], 'Variant SKU': ["'00451"], 'Variant Inventory Qty': ['20']})
    with pytest.raises(ValueError, match='export des PRODUITS'):
        comparer(pd.DataFrame({'Référence': ['00451'], 'Quantité': ['18']}), produits)


def test_plusieurs_emplacements_refuses():
    shopify = pd.read_csv(EX / 'export_shopify.csv', dtype=str, keep_default_na=False)
    shopify.loc[0, 'Location'] = 'Boutique'
    with pytest.raises(ValueError, match='plusieurs emplacements'):
        comparer(pd.DataFrame({'Référence': ['PED-102'], 'Quantité': ['4']}), shopify)


def test_colonne_manquante_message_clair():
    shopify = pd.read_csv(EX / 'export_shopify.csv', dtype=str, keep_default_na=False)
    with pytest.raises(ValueError, match='Quantité'):
        comparer(pd.DataFrame({'Référence': ['PED-102'], 'Stock': ['4']}), shopify)
