from sentence_transformers import CrossEncoder
from functools import lru_cache


@lru_cache(maxsize=1)
def charger_reranker():
    return CrossEncoder(
        "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1",
        device="cpu"
    )


def reranker(question, passages, top_k=3):

    if not passages:
        return []

    model = charger_reranker()

    paires = [(question, passage) for passage in passages]

    scores = model.predict(paires)

    resultats = sorted(
        zip(passages, scores),
        key=lambda x: x[1],
        reverse=True
    )

    return resultats[:top_k]


if __name__ == "__main__":

    question = "Comment fonctionne le Transformer ?"

    passages = [
        "PostgreSQL est une base de données relationnelle.",
        "Le Transformer repose sur le mécanisme d'attention.",
        "Docker permet de gérer des conteneurs.",
        "Le Transformer possède un encodeur et un décodeur."
    ]

    for passage, score in reranker(question, passages):
        print(f"Score : {score:.4f}")
        print(f"Passage : {passage}\n")