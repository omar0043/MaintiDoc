import hashlib
import streamlit as st
import ollama

from io import BytesIO
from PIL import Image, ImageOps

from agent_rag import (
    agent,
    creer_agent_document,
    repondre_avec_sources
)

from ingestion import indexer_pdf


st.set_page_config(
    page_title="MaintiDoc V2",
    page_icon="🛠️",
    layout="wide"
)

st.title("🛠️ MaintiDoc V2")
st.subheader("Assistant documentaire multimodal")


# Analyse des photographies avec Qwen Vision

def analyser_photo(contenu):

    with Image.open(BytesIO(contenu)) as image:

        image = ImageOps.exif_transpose(image)
        image = image.convert("RGB")
        image.thumbnail((1600, 1600))

        buffer = BytesIO()
        image.save(buffer, format="JPEG")

        image_bytes = buffer.getvalue()

    resultat = ollama.Client(timeout=240).chat(
        model="qwen2.5vl:3b",
        messages=[
            {
                "role": "user",
               "content": """
Analyse cet équipement industriel.

Observe la forme du carter, les raccordements,
les brides, les conduites et les composants visibles.

- Identifie uniquement les éléments reconnaissables.
- Ne devine pas la marque si elle est illisible.
- Ne déduis pas une panne à partir de la seule image.
- Si le type d'équipement est incertain, indique-le.
- Demande une photographie plus claire si nécessaire.

Réponds en français avec des phrases complètes.
""",
                "images": [image_bytes]
            }
        ],
        options={
            "temperature": 0,
            "num_predict": 250
        }
    )

    return resultat.message.content


# Initialisation de la session

if "messages" not in st.session_state:
    st.session_state.messages = []

if "agent_document" not in st.session_state:
    st.session_state.agent_document = None

if "pdf_id" not in st.session_state:
    st.session_state.pdf_id = None

if "analyses_photos" not in st.session_state:
    st.session_state.analyses_photos = {}


# Gestion des documents PDF

st.sidebar.header("📚 Documents")

pdf_upload = st.sidebar.file_uploader(
    "Charger un document PDF",
    type=["pdf"]
)

if pdf_upload is not None:

    contenu = pdf_upload.getvalue()

    pdf_id = hashlib.sha256(contenu).hexdigest()

    if st.sidebar.button("Indexer le document"):

        with st.spinner("Extraction et indexation en cours..."):

            try:

                index, stats = indexer_pdf(
                    contenu,
                    pdf_upload.name
                )

                st.session_state.agent_document = (
                    creer_agent_document(
                        index,
                        stats["image_store"]
                    )
                )

                st.session_state.stats = stats
                st.session_state.pdf_id = pdf_id
                st.session_state.messages = []

            except Exception as e:

                st.error(f"Erreur d'indexation : {e}")

    if st.session_state.pdf_id != pdf_id:

        st.info("Cliquez sur Indexer le document.")
        st.stop()

    st.sidebar.success(pdf_upload.name)

    stats = st.session_state.stats

    st.sidebar.write(f"{stats['pages']} pages")
    st.sidebar.write(f"{stats['images']} images")
    st.sidebar.write(f"{stats['tables']} tableaux")

else:

    if st.session_state.pdf_id is not None:

        st.session_state.messages = []

    st.session_state.agent_document = None
    st.session_state.pdf_id = None

    st.sidebar.success("Attention Is All You Need")
    st.sidebar.write("11 pages")
    st.sidebar.write("4 images")
    st.sidebar.write("3 tableaux")


# Importation des photographies

st.sidebar.divider()

st.sidebar.header("📷 Photographie")

photo_upload = st.sidebar.file_uploader(
    "Charger une photographie",
    type=["jpg", "jpeg", "png"],
    key="photo"
)

photo_bytes = None
analyser_seule = False

if photo_upload is not None:

    photo_bytes = photo_upload.getvalue()

    if len(photo_bytes) > 10 * 1024 * 1024:

        st.sidebar.error("La photographie dépasse 10 Mo.")
        photo_bytes = None

    else:

        st.sidebar.image(photo_bytes)

        analyser_seule = st.sidebar.button(
            "Analyser la photographie"
        )


# Gestion de la conversation

if st.sidebar.button("Nouvelle conversation"):

    st.session_state.messages = []


for message in st.session_state.messages:

    with st.chat_message(message["role"]):

        if message.get("image"):

            st.image(message["image"], width=300)

        st.markdown(message["content"])


question = st.chat_input(
    "Posez votre question sur le document ou la photographie..."
)

if analyser_seule and photo_bytes and not question:

    question = (
        "Identifie les éléments visibles et recherche "
        "les informations correspondantes dans le document."
    )


if question:

    st.session_state.messages.append({
        "role": "user",
        "content": question,
        "image": photo_bytes
    })

    with st.chat_message("user"):

        if photo_bytes:

            st.image(photo_bytes, width=300)

        st.write(question)

    with st.chat_message("assistant"):

        try:

            description = None
            question_rag = question

            # Analyse visuelle

            if photo_bytes:

                photo_id = hashlib.sha256(
                    photo_bytes
                ).hexdigest()

                if photo_id not in st.session_state.analyses_photos:

                    with st.spinner("Analyse de la photographie..."):

                        description = analyser_photo(
                            photo_bytes
                        )

                        st.session_state.analyses_photos[
                            photo_id
                        ] = description

                else:

                    description = (
                        st.session_state.analyses_photos[photo_id]
                    )

                question_rag = f"""
Question du technicien :
{question}

Observations visuelles non vérifiées :
{description}

Utilise ces observations pour rechercher les documents pertinents.

Distingue les observations visuelles des informations documentaires.
Ne présente pas les hypothèses comme des faits certains.
Demande une clarification si nécessaire.
"""

            # Recherche documentaire

            with st.spinner("Recherche documentaire..."):

                if st.session_state.agent_document is not None:

                    agent_actif = (
                        st.session_state.agent_document
                    )

                else:

                    agent_actif = agent

                reponse = repondre_avec_sources(
                    agent_actif,
                    question_rag
                )

            if description:

                reponse = (
                    "### 📷 Observations visuelles\n\n"
                    + description
                    + "\n\n### 📚 Réponse documentaire\n\n"
                    + reponse
                )

        except Exception as e:

            reponse = f"Erreur lors du traitement : {e}"

        st.markdown(reponse)

    st.session_state.messages.append({
        "role": "assistant",
        "content": reponse
    })