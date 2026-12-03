import sys
import tempfile
from pathlib import Path
import streamlit as st

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.acces import charger_utilisateurs, AccesRefuseError
from src.recherche import MoteurRechercheMultimodal

st.set_page_config(page_title="MaintiDoc — Recherche Multimodale", layout="wide")
st.title("MaintiDoc — Recherche Multimodale (Livrable 2)")

utilisateurs = charger_utilisateurs()
user_id = st.sidebar.selectbox("Utilisateur connecté", list(utilisateurs.keys()))
st.sidebar.write(f"**Rôle :** {utilisateurs[user_id]['role']}")
st.sidebar.write(f"**Groupes :** {', '.join(utilisateurs[user_id]['groupes'])}")

question = st.text_input("Question technique", placeholder="Ex : Que signifie le voyant rouge de pression d'huile ?")
mode = st.radio("Configuration", ["multimodal", "texte"], horizontal=True)
photo = st.file_uploader("Photo d'atelier (optionnel)", type=["jpg", "jpeg", "png"])


@st.cache_resource
def charger_moteur():
    return MoteurRechercheMultimodal()


if st.button("Rechercher") and question.strip():
    photo_tmp = None
    if photo is not None:
        with tempfile.NamedTemporaryFile(delete=False, suffix=Path(photo.name).suffix) as tmp:
            tmp.write(photo.read())
            photo_tmp = tmp.name

    try:
        moteur = charger_moteur()
        resultats = moteur.rechercher(
            question=question,
            utilisateur_id=user_id,
            photo_path=photo_tmp,
            mode=mode,
            top_k=5,
        )
        if not resultats:
            st.warning("Aucun résultat autorisé trouvé.")
        for i, r in enumerate(resultats, start=1):
            with st.expander(f"[{i}] {r['document_id']} | p.{r['page']} | {r['type_element']} | score={r['score']}"):
                st.write(r["contenu"])
                if r.get("image_path") and Path(r["image_path"]).is_file():
                    st.image(r["image_path"], width=320)
    except AccesRefuseError as e:
        st.error(f"Accès refusé : {e}")
