"""Vérifie le traitement avec les fichiers de démo.  Lancer avec :  python -m pytest -q"""
import io
from pathlib import Path

import pandas as pd
import pytest

from traitement import comparer, lire_tableau, rapport_excel, traiter

EX = Path(__file__).parent / 'exemples'


def demo():
    with open(EX / 'fournisseur.xlsx', 'rb') as f, open(EX / 'export_shopify.csv', 'rb') as s:
        return traiter(f, 'fournisseur.xlsx', s)


def test_seules_les_mises_a_jour_valides_sont_exportees():
    r = demo()
    sortie = pd.read_csv(io.BytesIO(r.csv), dtype=str, keep_default_na=False)
    assert dict(zip(sortie['SKU'], sortie['On hand (new)'])) == {'PED-102': '4', 'SEL-210': '0', '00451': '18'}
    # « On hand (current) » reste celui de l'export : Shopify s'en sert pour refuser un import périmé
    assert dict(zip(sortie['SKU'], sortie['On hand (current)'])) == {'PED-102': '12', 'SEL-210': '7', '00451': '20'}


def test_colonnes_identiques_a_l_export():
    r = demo()
    export = pd.read_csv(EX / 'export_shopify.csv', dtype=str, keep_default_na=False)
    sortie = pd.read_csv(io.BytesIO(r.csv), dtype=str, keep_default_na=False)
    assert list(sortie.columns) == list(export.columns)


def test_cas_particuliers_signales():
    r = demo()
    assert {e['reference']: e['raison'].split(' (')[0].split(' «')[0] for e in r.exclus} == {
        'GAN-M': 'Référence en double dans le fichier fournisseur',
        'LAM-01': 'Quantité invalide'}
    assert r.absents == ['CHA-700-28']  # signalée, et surtout PAS mise à zéro
    assert r.inconnus == ['CAS-900']
    assert r.inchanges == 1
    assert [f"{c['sku']} | {c['actuel']} → {c['nouveau']}" for c in r.changements][0] == 'PED-102 | 12 → 4'


def test_rapport_excel_contient_tout():
    rapport = pd.read_excel(io.BytesIO(rapport_excel(demo())), dtype=str)
    assert dict(zip(rapport['Référence'], rapport['Résultat'])) == {
        'PED-102': 'Mise à jour', 'SEL-210': 'Mise à jour', '00451': 'Mise à jour', 'GAN-M': 'Exclu', 'LAM-01': 'Exclu',
        'CHA-700-28': 'Absent du fichier fournisseur', 'CAS-900': 'Inconnu de la boutique'}


def test_csv_fournisseur_point_virgule_et_zero_en_tete():
    fournisseur = lire_tableau(io.BytesIO('Référence;Quantité\n00451;3\n'.encode()), 'f.csv')
    shopify = pd.read_csv(EX / 'export_shopify.csv', dtype=str, keep_default_na=False)
    r = comparer(fournisseur, shopify)
    assert [(c['sku'], c['nouveau']) for c in r.changements] == [('00451', 3)]


def test_apostrophe_de_shopify_devant_le_sku():
    shopify = pd.read_csv(EX / 'export_shopify.csv', dtype=str, keep_default_na=False)
    shopify.loc[shopify['SKU'] == '00451', 'SKU'] = "'00451"  # comme dans les vrais exports Shopify
    r = comparer(pd.DataFrame({'Référence': ['00451'], 'Quantité': ['18']}), shopify)
    assert [(c['sku'], c['nouveau']) for c in r.changements] == [('00451', 18)]
    sortie = pd.read_csv(io.BytesIO(r.csv), dtype=str, keep_default_na=False)
    assert list(sortie['SKU']) == ["'00451"]  # renvoyé à Shopify tel qu'il l'a écrit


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
