import streamlit as st
from agent_rag import poser_question_agent

st.set_page_config(
    page_title="MaintiDoc",
    page_icon="🛠️",
    layout="wide"
)

st.title("🛠️ MaintiDoc")
st.subheader("Assistant documentaire multimodal")

st.sidebar.header("Document indexé")
st.sidebar.success("Attention Is All You Need.pdf")
st.sidebar.write("11 pages")
st.sidebar.write("4 images")
st.sidebar.write("3 tableaux")

if "messages" not in st.session_state:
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
        with st.spinner("Recherche dans les documents..."):
            reponse = poser_question_agent(question)
            st.markdown(reponse)

    st.session_state.messages.append({
        "role": "assistant",
        "content": reponse
    })