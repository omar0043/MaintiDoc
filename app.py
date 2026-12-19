
import os
import uuid
import hashlib
import streamlit as st
import ollama

from io import BytesIO
from PIL import Image, ImageOps
from langgraph.types import Command

from agent_rag import (
    agent,
    creer_agent_document,
    repondre_avec_sources
)

from ingestion import indexer_pdf

from workflow_maintenance import (
    graph,
    consulter_maintenance,
    creer_jeton_approbation
)


st.set_page_config(
    page_title="MaintiDoc V3",
    page_icon="🛠️",
    layout="wide"
)

st.title("🛠️ MaintiDoc V3")
st.subheader("Assistant intelligent de maintenance industrielle")


# ==================================================
# SÉLECTION DU MODE
# ==================================================

mode = st.sidebar.radio(
    "Mode de fonctionnement",
    [
        "📚 Assistant documentaire",
        "🔧 Gestion de maintenance MCP"
    ]
)

st.sidebar.divider()


# ==================================================
# PARTIE 3 : LANGGRAPH ET MCP
# ==================================================

def afficher_maintenance():

    st.header("🔧 Gestion de maintenance")

    utilisateur = os.getenv("MAINTIDOC_USER_ID", "")
    role = os.getenv("MAINTIDOC_ROLE", "")

    equipements = [
        item.strip()
        for item in os.getenv(
            "MAINTIDOC_EQUIPMENT_IDS", ""
        ).split(",")
        if item.strip()
    ]

    if not utilisateur or not role or not equipements:

        st.error(
            "Configuration MCP manquante. "
            "Vérifie les variables d'environnement."
        )

        return

    st.sidebar.write(f"Utilisateur : {utilisateur}")
    st.sidebar.write(f"Rôle : {role}")

    for cle in [
        "maintenance_en_attente",
        "maintenance_consultation",
        "maintenance_resultat"
    ]:

        if cle not in st.session_state:
            st.session_state[cle] = None

    identite = (utilisateur, role)

    if st.session_state.get(
        "maintenance_identite"
    ) != identite:

        st.session_state.maintenance_identite = identite
        st.session_state.maintenance_en_attente = None
        st.session_state.maintenance_consultation = None
        st.session_state.maintenance_resultat = None

    attente = st.session_state.maintenance_en_attente

    if not attente:

        equipment_id = st.selectbox(
            "Sélectionner un équipement",
            equipements
        )

        demande = st.text_area(
            "Décrire le problème rencontré",
            placeholder=(
                "Exemple : bruit inhabituel constaté "
                "sur la pompe PUMP-001."
            ),
            max_chars=1000
        )

        col1, col2 = st.columns(2)

        consulter = col1.button(
            "Consulter l'équipement"
        )

        generer = col2.button(
            "Générer un brouillon",
            disabled=role != "technicien"
        )

        if consulter:

            try:

                with st.spinner(
                    "Consultation du serveur MCP..."
                ):

                    donnees = consulter_maintenance({
                        "equipment_id": equipment_id
                    })

                st.session_state.maintenance_consultation = {
                    "equipment_id": equipment_id,
                    **donnees
                }

                st.session_state.maintenance_resultat = None

            except Exception as e:

                st.error(f"Erreur MCP : {e}")

        if generer:

            if not demande.strip():

                st.warning("Décris le problème rencontré.")

            else:

                try:

                    config = {
                        "configurable": {
                            "thread_id": uuid.uuid4().hex
                        }
                    }

                    with st.spinner(
                        "Consultation MCP et génération du brouillon..."
                    ):

                        resultat = graph.invoke(
                            {
                                "equipment_id": equipment_id,
                                "demande": demande.strip(),
                                "utilisateur": utilisateur
                            },
                            config=config
                        )

                    interruption = resultat[
                        "__interrupt__"
                    ][0]

                    st.session_state.maintenance_consultation = {
                        "equipment_id": equipment_id,
                        "historique": resultat.get(
                            "historique", []
                        ),
                        "tickets_ouverts": resultat.get(
                            "tickets_ouverts", []
                        )
                    }

                    st.session_state.maintenance_en_attente = {
                        "config": config,
                        "brouillon": interruption.value[
                            "brouillon"
                        ],
                        "utilisateur": utilisateur
                    }

                    st.session_state.maintenance_resultat = None

                    st.rerun()

                except Exception as e:

                    st.error(
                        f"Erreur du workflow : {e}"
                    )

    # Affichage des données du serveur MCP

    consultation = (
        st.session_state.maintenance_consultation
    )

    if consultation:

        st.subheader(
            "Équipement : "
            + consultation["equipment_id"]
        )

        col1, col2 = st.columns(2)

        with col1:

            st.subheader("📋 Historique")

            historique = consultation["historique"]

            if historique:

                for item in historique:

                    st.write(
                        f"**{item['date']}** — "
                        f"{item['intervention']}"
                    )

            else:

                st.info("Aucune intervention enregistrée.")

        with col2:

            st.subheader("🎫 Tickets ouverts")

            tickets = consultation["tickets_ouverts"]

            if tickets:

                for ticket in tickets:

                    with st.expander(
                        ticket["id"] + " — " + ticket["title"]
                    ):

                        st.write(ticket["description"])
                        st.caption(ticket["statut"])

            else:

                st.info("Aucun ticket ouvert.")

    # Validation humaine

    attente = st.session_state.maintenance_en_attente

    if attente:

        st.divider()
        st.subheader("📝 Brouillon du ticket")

        brouillon = attente["brouillon"]

        st.warning(
            "Validation humaine obligatoire. "
            "Ce ticket n'a pas encore été créé."
        )

        st.write(
            "**Équipement :**",
            brouillon["equipment_id"]
        )

        st.write(
            "**Titre :**",
            brouillon["title"]
        )

        st.write(
            "**Description :**",
            brouillon["description"]
        )

        confirmation = st.checkbox(
            "J'ai vérifié le contenu de ce ticket.",
            key=(
                "confirmation_"
                + attente["config"]["configurable"]["thread_id"]
            )
        )

        col1, col2 = st.columns(2)

        approuver = col1.button(
            "✅ Approuver et créer",
            type="primary",
            disabled=(
                not confirmation
                or role != "technicien"
                or utilisateur != attente["utilisateur"]
                or brouillon["equipment_id"] not in equipements
            )
        )

        refuser = col2.button(
            "❌ Refuser le ticket"
        )

        if approuver or refuser:

            try:

                if approuver:

                    decision = {
                        "approval_token":
                            creer_jeton_approbation(brouillon)
                    }

                else:

                    decision = {"refus": True}

                with st.spinner(
                    "Reprise du workflow LangGraph..."
                ):

                    resultat = graph.invoke(
                        Command(resume=decision),
                        config=attente["config"]
                    )

                st.session_state.maintenance_resultat = (
                    resultat["resultat_ticket"]
                )

                st.session_state.maintenance_en_attente = None

                # Évite d'afficher une liste de tickets périmée.
                st.session_state.maintenance_consultation = None

                st.rerun()

            except Exception as e:

                st.session_state.maintenance_en_attente = None
                st.session_state.maintenance_consultation = None

                st.session_state.maintenance_resultat = {
                    "statut": "erreur",
                    "message": str(e)
                }

                st.rerun()

    # Résultat final

    resultat = st.session_state.maintenance_resultat

    if resultat:

        statut = resultat.get("statut")

        if statut == "cree":

            st.success("Ticket créé avec succès !")
            st.write("Identifiant :", resultat["ticket_id"])

        elif statut == "annule":

            st.info("Ticket refusé. Aucune création effectuée.")

        elif statut == "deja_existant":

            st.warning("Ticket déjà existant. Aucun doublon créé.")
            st.write("Identifiant :", resultat.get("ticket_id"))

        else:

            st.error(
                "Le workflow n'a pas pu être confirmé. "
                "Consulte les tickets avant toute nouvelle tentative."
            )

        if st.button("Nouvelle demande"):

            st.session_state.maintenance_resultat = None
            st.session_state.maintenance_consultation = None

            st.rerun()


if mode == "🔧 Gestion de maintenance MCP":

    afficher_maintenance()

    st.stop()


# ==================================================
# PARTIES 1 ET 2 : RAG MULTIMODAL
# ==================================================

st.header("Assistant documentaire multimodal")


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


# Gestion des PDF

st.sidebar.header("📚 Documents")

pdf_upload = st.sidebar.file_uploader(
    "Charger un document PDF",
    type=["pdf"]
)

if pdf_upload is not None:

    contenu = pdf_upload.getvalue()
    pdf_id = hashlib.sha256(contenu).hexdigest()

    if st.sidebar.button("Indexer le document"):

        with st.spinner(
            "Extraction et indexation en cours..."
        ):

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

        st.sidebar.error(
            "La photographie dépasse 10 Mo."
        )

        photo_bytes = None

    else:

        st.sidebar.image(photo_bytes)

        analyser_seule = st.sidebar.button(
            "Analyser la photographie"
        )


# Conversation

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

            if photo_bytes:

                photo_id = hashlib.sha256(
                    photo_bytes
                ).hexdigest()

                if photo_id not in (
                    st.session_state.analyses_photos
                ):

                    with st.spinner(
                        "Analyse de la photographie..."
                    ):

                        description = analyser_photo(
                            photo_bytes
                        )

                        st.session_state.analyses_photos[
                            photo_id
                        ] = description

                else:

                    description = (
                        st.session_state.analyses_photos[
                            photo_id
                        ]
                    )

                question_rag = f"""
Question du technicien :
{question}

Observations visuelles non vérifiées :
{description}

Utilise ces observations pour rechercher
les documents pertinents.

Distingue les observations visuelles des
informations documentaires.

Ne présente pas les hypothèses comme
des faits certains.

Demande une clarification si nécessaire.
"""

            with st.spinner(
                "Recherche documentaire..."
            ):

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
