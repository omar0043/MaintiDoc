import json
import random
import csv

import numpy as np

from pathlib import Path
from sentence_transformers import SentenceTransformer


BASE = Path(__file__).resolve().parent
DATA = BASE / "dataset"


def lire_jsonl(chemin):

    with chemin.open(encoding="utf-8") as f:

        return [
            json.loads(ligne)
            for ligne in f
            if ligne.strip()
        ]


questions = lire_jsonl(
    DATA / "questions_candidates.jsonl"
)

corpus = lire_jsonl(
    DATA / "corpus.jsonl"
)

corpus = [
    p for p in corpus
    if p["source"] != "replace_vbelts_motor_systemts5.pdf"
]

rng = random.Random(42)

print("Chargement du modèle d'embeddings...")

model = SentenceTransformer(
    "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
    device="cpu"
)

print("Calcul des embeddings du corpus...")

embeddings = model.encode(
    [p["passage"] for p in corpus],
    normalize_embeddings=True,
    show_progress_bar=True
)

embeddings_questions = model.encode(
    [q["question"] for q in questions],
    normalize_embeddings=True,
    show_progress_bar=True
)

dataset = []

for numero, q in enumerate(questions, start=1):

    scores = embeddings @ embeddings_questions[numero - 1]

    classement = np.argsort(scores)[::-1]

    candidats = [
        int(i) for i in classement
        if corpus[i]["id"] != q["passage_id"]
        and corpus[i]["source"] != q["source"]
        and (
            not q.get("preuve")
            or q["preuve"] not in corpus[i]["passage"]
        )
    ]

    if len(candidats) < 3:
        continue

    # Exemple positif

    dataset.append({
        "question_id": numero,
        "question": q["question"],
        "passage": q["passage"],
        "source": q["source"],
        "page": q["page"],
        "passage_id": q["passage_id"],
        "label_propose": 1,
        "type": "positif",
        "statut_validation": "a_verifier"
    })

    # Deux négatifs difficiles

    difficiles = candidats[:2]

    # Un négatif moins similaire

    faciles = [
        i for i in candidats[-50:]
        if i not in difficiles
    ]

    facile = rng.choice(faciles)

    for i in difficiles + [facile]:

        p = corpus[i]

        dataset.append({
            "question_id": numero,
            "question": q["question"],
            "passage": p["passage"],
            "source": p["source"],
            "page": p["page"],
            "passage_id": p["id"],
            "label_propose": 0,
            "type": (
                "negatif_difficile"
                if i in difficiles
                else "negatif_facile"
            ),
            "statut_validation": "a_verifier"
        })


with (DATA / "dataset_candidates.jsonl").open(
    "w", encoding="utf-8"
) as f:

    for exemple in dataset:

        f.write(
            json.dumps(exemple, ensure_ascii=False) + "\n"
        )


# Export CSV pour la validation humaine

with (DATA / "dataset_a_verifier.csv").open(
    "w",
    encoding="utf-8-sig",
    newline=""
) as f:

    writer = csv.DictWriter(
        f,
        fieldnames=list(dataset[0].keys()) + [
            "label_final",
            "commentaire"
        ],
        delimiter=";"
    )

    writer.writeheader()
    writer.writerows(dataset)


print("\nDataset candidat généré !")
print("Total :", len(dataset))
print("Positifs :", sum(
    p["label_propose"] == 1 for p in dataset
))
print("Négatifs :", sum(
    p["label_propose"] == 0 for p in dataset
))