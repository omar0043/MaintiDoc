from pathlib import Path
import pandas as pd
from sentence_transformers import CrossEncoder

fichier = Path("dataset/dataset_preannote.csv")

if not fichier.exists():
    fichier = Path("dataset/dataset_a_verifier.csv")

df = pd.read_csv(fichier, sep=None, engine="python")

print("Chargement du reranker...")

model = CrossEncoder(
    "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1"
)

paires = list(zip(df["question"], df["passage"]))

print("Analyse des exemples...")

scores = model.predict(
    paires,
    batch_size=16,
    show_progress_bar=True
)

df["score_reranker"] = scores

df["suggestion_reranker"] = (scores >= 0).astype(int)

df["accord_reranker"] = (
    df["suggestion_reranker"] == df["label_propose"]
)

df["priorite_controle"] = "normale"

df.loc[
    (~df["accord_reranker"]) | 
    (df["score_reranker"].abs() < 1),
    "priorite_controle"
] = "haute"

df.to_csv(
    "dataset/dataset_prevalidation.csv",
    index=False,
    sep=";",
    encoding="utf-8-sig"
)

print("\nPrévalidation terminée !")
print("Total :", len(df))
print(df["priorite_controle"].value_counts())