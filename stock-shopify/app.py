"""Page unique : ajout des deux fichiers, aperçu des changements, téléchargement du CSV pour Shopify.

Lancer avec :  streamlit run app.py
"""
import json
from datetime import datetime
from pathlib import Path

import pandas as pd
import streamlit as st

from traitement import comparer, deviner_colonnes, emplacements, fichier_csv, lire_tableau, rapport_excel

ICI = Path(__file__).parent
REGLAGES = ICI / 'reglages_fournisseurs.json'  # colonnes mémorisées pour chaque fournisseur
HISTORIQUE = ICI / 'historique'                # une copie de chaque fichier préparé


def charger_reglages():
    try:
        return json.loads(REGLAGES.read_text(encoding='utf-8'))
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def archiver(nom_fournisseur, csv, rapport):
    dossier = HISTORIQUE / f"{datetime.now():%Y-%m-%d_%Hh%M%S}_{''.join(c for c in nom_fournisseur if c.isalnum()) or 'fournisseur'}"
    dossier.mkdir(parents=True, exist_ok=True)
    (dossier / 'inventaire_a_importer.csv').write_bytes(csv)
    (dossier / 'rapport_stock.xlsx').write_bytes(rapport)


st.set_page_config(page_title='Stock fournisseur → Shopify', page_icon='📦')
st.title('📦 Stock fournisseur → Shopify')
st.caption('Export Shopify : Produits › Inventaire › Exporter, option « Tous les états », fichier CSV simple.')

fichier_f = st.file_uploader('1. Fichier du fournisseur (Excel .xlsx ou CSV)', type=['xlsx', 'csv'])
fichier_s = st.file_uploader('2. Export d’inventaire Shopify (CSV)', type=['csv'])
if not (fichier_f and fichier_s):
    st.stop()

try:
    fournisseur = lire_tableau(fichier_f, fichier_f.name)
    shopify = lire_tableau(fichier_s, 'export.csv')
except ValueError as erreur:
    st.error(str(erreur))
    st.stop()

# ---------- Réglages : quel fournisseur, quelles colonnes, quel emplacement ----------
with st.expander('⚙️ Réglages du fournisseur', expanded=True):
    reglages = charger_reglages()
    choix = st.selectbox('Fournisseur', ['Nouveau fournisseur'] + sorted(reglages))
    colonnes = list(fournisseur.columns)
    ref_def, qte_def = (reglages[choix]['ref'], reglages[choix]['qte']) if choix in reglages else deviner_colonnes(fournisseur)
    g, d = st.columns(2)
    col_ref = g.selectbox('Colonne des références', colonnes, index=colonnes.index(ref_def) if ref_def in colonnes else 0)
    col_qte = d.selectbox('Colonne des quantités', colonnes, index=colonnes.index(qte_def) if qte_def in colonnes else min(1, len(colonnes) - 1))
    lieux = emplacements(shopify)
    lieu = st.selectbox('Emplacement Shopify alimenté par ce fournisseur', lieux) if len(lieux) > 1 else None
    nom = st.text_input('Nom du fournisseur (pour retrouver ces réglages la prochaine fois)', '' if choix == 'Nouveau fournisseur' else choix)
    if st.button('💾 Enregistrer ces réglages', disabled=not nom.strip()):
        reglages[nom.strip()] = {'ref': col_ref, 'qte': col_qte}
        REGLAGES.write_text(json.dumps(reglages, ensure_ascii=False, indent=2), encoding='utf-8')
        st.success(f'Réglages enregistrés pour « {nom.strip()} ».')

try:
    r = comparer(fournisseur, shopify, col_ref, col_qte, lieu)
except ValueError as erreur:
    st.error(str(erreur))
    st.stop()

# ---------- Résultat ----------
a, b, c, d = st.columns(4)
a.metric('Mises à jour', len(r.changements))
b.metric('Inchangés', r.inchanges)
c.metric('Exclus', len(r.exclus))
d.metric('Absents chez le fournisseur', len(r.absents))

st.subheader('Changements proposés')
refuses = set()
if r.changements:
    alertes = sum(1 for x in r.changements if x['alerte'])
    if alertes:
        st.warning(f'{alertes} changement(s) très important(s) : vérifiez qu’il ne s’agit pas d’une erreur du fournisseur.')
    st.caption('Décochez une ligne pour ne pas l’inclure dans le fichier.')
    tableau = st.data_editor(
        pd.DataFrame([{'Appliquer': True, 'Référence': x['sku'], 'Produit': x['produit'],
                       'Changement': f"{x['actuel']} → {x['nouveau']}", 'Alerte': f"⚠️ {x['alerte']}" if x['alerte'] else ''}
                      for x in r.changements]),
        hide_index=True, use_container_width=True, disabled=['Référence', 'Produit', 'Changement', 'Alerte'])
    refuses = set(tableau.loc[~tableau['Appliquer'], 'Référence'])
else:
    st.info('Aucun stock à mettre à jour.')

if r.exclus:
    st.subheader('⚠️ Lignes exclues du CSV')
    st.dataframe(pd.DataFrame(r.exclus).rename(columns={'reference': 'Référence', 'raison': 'Raison'}),
                 hide_index=True, use_container_width=True)
if r.absents:
    st.subheader('Absentes du fichier fournisseur (stock laissé tel quel)')
    st.write(', '.join(r.absents))
if r.inconnus:
    st.subheader('Références fournisseur inconnues de la boutique (ignorées)')
    st.write(', '.join(r.inconnus))

csv, rapport = fichier_csv(r, refuses), rapport_excel(r, refuses)
gauche, droite = st.columns(2)
gauche.download_button('⬇️ Télécharger le CSV à importer dans Shopify', csv, 'inventaire_a_importer.csv', 'text/csv',
                       disabled=len(r.changements) == len(refuses), type='primary',
                       on_click=archiver, args=(nom or fichier_f.name, csv, rapport))
droite.download_button('📄 Exporter le rapport (Excel)', rapport, 'rapport_stock.xlsx',
                       'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
st.caption('Puis dans Shopify : Produits › Inventaire › Importer. Si le stock a bougé depuis l’export, '
           'Shopify refuse les lignes concernées (comparaison avec « On hand (current) ») : refaites un export.')

passes = sorted(HISTORIQUE.glob('*'), reverse=True)[:10] if HISTORIQUE.exists() else []
if passes:
    with st.expander(f'🕘 Historique ({len(passes)} derniers fichiers préparés, dossier « historique »)'):
        st.write('\n'.join(f'- {p.name}' for p in passes))
