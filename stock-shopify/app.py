"""Page unique : ajout des deux fichiers, aperçu des changements, téléchargement du CSV pour Shopify.

Lancer avec :  streamlit run app.py
"""
import pandas as pd
import streamlit as st

from traitement import COL_QTE_FOURNISSEUR, COL_REF_FOURNISSEUR, fichier_csv, rapport_excel, traiter

st.set_page_config(page_title='Stock fournisseur → Shopify', page_icon='📦')
st.title('📦 Stock fournisseur → Shopify')
st.caption(f'Fichier fournisseur attendu : colonnes « {COL_REF_FOURNISSEUR} » et « {COL_QTE_FOURNISSEUR} ». '
           'Export Shopify : Produits › Inventaire › Exporter, option « All states », un seul emplacement.')

fournisseur = st.file_uploader('1. Fichier du fournisseur (Excel .xlsx ou CSV)', type=['xlsx', 'csv'])
shopify = st.file_uploader('2. Export d’inventaire Shopify (CSV)', type=['csv'])

if fournisseur and shopify:
    try:
        r = traiter(fournisseur, fournisseur.name, shopify)
    except ValueError as erreur:
        st.error(str(erreur))
        st.stop()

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

    gauche, droite = st.columns(2)
    gauche.download_button('⬇️ Télécharger le CSV à importer dans Shopify', fichier_csv(r, refuses), 'inventaire_a_importer.csv',
                           'text/csv', disabled=len(r.changements) == len(refuses), type='primary')
    droite.download_button('📄 Exporter le rapport (Excel)', rapport_excel(r, refuses), 'rapport_stock.xlsx',
                           'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    st.caption('Puis dans Shopify : Produits › Inventaire › Importer. Si le stock a bougé depuis l’export, '
               'Shopify refuse les lignes concernées (comparaison avec « On hand (current) ») : refaites un export.')
