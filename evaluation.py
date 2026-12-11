import csv
import gc
import math
import numpy as np

from pathlib import Path
from collections import defaultdict
from sentence_transformers import CrossEncoder
from rag import embed_model


BASE = Path(__file__).resolve().parent

DATASET = BASE / "dataset" / "MaintiDoc_evaluation_independante.csv"

MODELE_INITIAL = "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1"

MODELE_ADAPTE = BASE / "models" / "reranker_maintidoc"


with DATASET.open(encoding="utf-8-sig", newline="") as f:

    donnees = [
        r for r in csv.DictReader(f, delimiter=";")
        if r["split"] == "test"
    ]


groupes = defaultdict(list)

for row in donnees:
    groupes[row["question_id"]].append(row)


def ndcg(labels, k=5):

    dcg = sum(
        label / math.log2(i + 2)
        for i, label in enumerate(labels[:k])
    )

    ideal = sorted(labels, reverse=True)

    idcg = sum(
        label / math.log2(i + 2)
        for i, label in enumerate(ideal[:k])
    )

    return dcg / idcg if idcg else 0


def mrr(labels, k=10):

    for i, label in enumerate(labels[:k], start=1):

        if label == 1:
            return 1 / i

    return 0


def similarite(a, b):

    a = np.array(a)
    b = np.array(b)

    denominateur = np.linalg.norm(a) * np.linalg.norm(b)

    return np.dot(a, b) / denominateur if denominateur else 0


def evaluer(nom, fonction_score):

    ndcgs = []
    mrrs = []

    for groupe in groupes.values():

        question = groupe[0]["question"]

        passages = [r["passage"] for r in groupe]

        scores = fonction_score(question, passages)

        classement = sorted(
            zip(groupe, scores),
            key=lambda x: (-float(x[1]), x[0]["passage_id"])
        )

        labels = [
            int(row["label"])
            for row, score in classement
        ]

        ndcgs.append(ndcg(labels))
        mrrs.append(mrr(labels))

    resultat = {
        "configuration": nom,
        "ndcg@5": float(np.mean(ndcgs)),
        "mrr@10": float(np.mean(mrrs))
    }

    print(resultat)

    return resultat


def sans_reranker(question, passages):

    q = embed_model.get_query_embedding(question)

    embeddings = embed_model.get_text_embedding_batch(passages)

    return [
        similarite(q, p)
        for p in embeddings
    ]


resultats = []

print("Évaluation sans reranker...")

resultats.append(
    evaluer("Sans reranker", sans_reranker)
)


for nom, chemin in [
    ("Reranker initial", MODELE_INITIAL),
    ("Reranker adapté", str(MODELE_ADAPTE))
]:

    print("\nÉvaluation :", nom)

    model = CrossEncoder(
        chemin,
        max_length=320,
        device="cpu"
    )

    resultats.append(
        evaluer(
            nom,
            lambda q, passages: model.predict(
                [(q, p) for p in passages],
                batch_size=8,
                show_progress_bar=False
            )
        )
    )

    del model
    gc.collect()


with open(
    BASE / "dataset" / "resultats_evaluation.csv",
    "w",
    encoding="utf-8-sig",
    newline=""
) as f:

    writer = csv.DictWriter(
        f,
        fieldnames=[
            "configuration",
            "ndcg@5",
            "mrr@10"
        ],
        delimiter=";"
    )

    writer.writeheader()
    writer.writerows(resultats)


print("\nÉvaluation terminée !")

for r in resultats:

    print(
        r["configuration"],
        "| nDCG@5 :", round(r["ndcg@5"], 4),
        "| MRR@10 :", round(r["mrr@10"], 4)
    )