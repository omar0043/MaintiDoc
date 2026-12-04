import hashlib
import streamlit as st

from agent_rag import (
    poser_question_agent,
    creer_agent_document
)
from ingestion import indexer_pdf

st.set_page_config(
    page_title="MaintiDoc",
    page_icon="🛠️",
    layout="wide"
)

st.title("🛠️ MaintiDoc")
st.subheader("Assistant documentaire multimodal")

st.sidebar.header("Documents")

if "messages" not in st.session_state:
    st.session_state.messages = []

if "agent_document" not in st.session_state:
    st.session_state.agent_document = None

if "pdf_id" not in st.session_state:
    st.session_state.pdf_id = None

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
                    creer_agent_document(index, stats["image_store"])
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

if st.sidebar.button("Nouvelle conversation"):
    st.session_state.messages = []

for message in st.session_state.messages:

    with st.chat_message(message["role"]):
        st.markdown(message["content"])

question = st.chat_input("Posez votre question...")

if question:

    st.session_state.messages.append({
        "role": "user",
        "content": question
    })

    with st.chat_message("user"):
        st.write(question)

    with st.chat_message("assistant"):

        with st.spinner("Recherche documentaire..."):

            if st.session_state.agent_document is not None:

                resultat = st.session_state.agent_document.invoke(
                    {"messages": [("user", question)]},
                    config={"recursion_limit": 10}
                )

                reponse = resultat["messages"][-1].content

            else:
                reponse = poser_question_agent(question)

            st.markdown(reponse)

    st.session_state.messages.append({
        "role": "assistant",
        "content": reponse
    })