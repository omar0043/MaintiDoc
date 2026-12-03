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
    num_predict=700
)

agent = create_agent(
    model=llm,
    tools=[
        rechercher_texte,
        rechercher_tableaux,
        rechercher_images
    ],
system_prompt="""
Tu es MaintiDoc, un assistant documentaire multimodal.

- Utilise obligatoirement les outils de recherche.
- Réponds en français.
- Pour les schémas, utilise rechercher_images.
- Pour les tableaux, respecte les lignes et les colonnes.
- Réponds uniquement à partir des résultats des outils.
- Limite ta réponse à 150 mots.
- Indique les références des pages dès le début.
- N'invente aucune information.
Utilise les références vérifiées pour identifier les figures.
N'invente jamais un numéro de figure.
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