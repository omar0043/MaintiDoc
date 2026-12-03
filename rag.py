import os
import ollama

from pathlib import Path
from dotenv import load_dotenv
from llama_index.core import VectorStoreIndex
from llama_index.embeddings.huggingface import HuggingFaceEmbedding
from llama_index.vector_stores.postgres import PGVectorStore

BASE = Path(__file__).parent
load_dotenv(BASE / ".env")

embed_model = HuggingFaceEmbedding(
    model_name="sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
)

vector_store = PGVectorStore.from_params(
    database=os.environ["DB_NAME"],
    host=os.environ["DB_HOST"],
    password=os.environ["DB_PASSWORD"],
    port=int(os.environ["DB_PORT"]),
    user=os.environ["DB_USER"],
    table_name="maintidoc",
    embed_dim=384
)

index = VectorStoreIndex.from_vector_store(
    vector_store=vector_store,
    embed_model=embed_model
)

retriever = index.as_retriever(similarity_top_k=4)


def poser_question(question):

    resultats = retriever.retrieve(question)

    contexte = "\n\n".join(
        f"Page {r.node.metadata['page']} | "
        f"Type : {r.node.metadata['type']}\n"
        f"{r.node.get_content()}"
        for r in resultats
    )

    prompt = f"""
    Réponds uniquement à partir du contexte fourni.
    Cite les numéros de pages.
    Si la réponse est absente, indique-le.

    Contexte :
    {contexte}

    Question :
    {question}
    """

    response = ollama.chat(
        model="qwen2.5:3b",
        messages=[
            {"role": "user", "content": prompt}
        ],
        options={
    "temperature": 0.1,
    "repeat_penalty": 1.2,
    "num_predict": 350
}
    )

    sources = sorted({
        r.node.metadata["page"]
        for r in resultats
    })

    return (
        response.message.content
        + "\n\nPages consultées : "
        + ", ".join(map(str, sources))
    )

if __name__ == "__main__":
    question = "Explain multi-head attention."
    print(poser_question(question))