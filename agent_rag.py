from langchain.agents import create_agent
from langchain_ollama import ChatOllama

from outils import (
    rechercher_texte,
    rechercher_tableaux,
    rechercher_images
)

llm = ChatOllama(
    model="qwen2.5:3b",
    temperature=0,
    num_predict=500
)

agent = create_agent(
    model=llm,
    tools=[
        rechercher_texte,
        rechercher_tableaux,
        rechercher_images
    ],
    system_prompt="""
    Tu es MaintiDoc, un assistant documentaire.

    Utilise les outils de recherche adaptés à la question.
    Réponds uniquement à partir des informations retrouvées.
    Cite les pages du document.
    Pour la recherche CLIP, formule la requête en anglais.
    Si les informations sont insuffisantes, indique-le.
    Ne donne aucune instruction de maintenance non documentée.
    """
)


def poser_question_agent(question):

    resultat = agent.invoke(
        {"messages": [("user", question)]},
        config={"recursion_limit": 10}
    )

    return resultat["messages"][-1].content


if __name__ == "__main__":

    question = "Explique le Multi-Head Attention en citant les pages."

    print(poser_question_agent(question))