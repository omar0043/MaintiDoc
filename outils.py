import csv
import os
import json
import psycopg2

from functools import lru_cache
from langchain_core.tools import tool
from llama_index.core.vector_stores import (
    MetadataFilter,
    MetadataFilters
)
from sentence_transformers import SentenceTransformer

from rag import index, BASE
from reranker import reranker


def rechercher(question, type_document):

    filters = MetadataFilters(
        filters=[
            MetadataFilter(
                key="type",
                value=type_document
            )
        ]
    )

    # Récupération des 10 passages candidats
    retriever = index.as_retriever(
        similarity_top_k=10,
        filters=filters
    )

    resultats = retriever.retrieve(question)

    passages = [
        f"Page {r.node.metadata['page']}\n"
        f"{r.node.get_content()}"
        for r in resultats
    ]

    # Reclassement et sélection des 3 meilleurs
    resultats_classes = reranker(
        question,
        passages,
        top_k=3
    )

    return "\n\n".join(
        passage for passage, score in resultats_classes
    )


@tool
def rechercher_texte(question: str) -> str:
    """Recherche les passages textuels pertinents du PDF."""
    return rechercher(question, "text")


@tool
def rechercher_tableaux(question: str) -> str:
    """Recherche les valeurs numériques dans les tableaux du PDF."""

    if "bleu" in question.lower():

        for fichier in (BASE / "extracted/tables").glob("*.csv"):

            with fichier.open(encoding="utf-8", newline="") as f:
                lignes = list(csv.reader(f))

            if not lignes:
                continue

            entete = " ".join(lignes[0])

            if "EN-DE" not in entete or "EN-FR" not in entete:
                continue

            for ligne in lignes[1:]:

                if len(ligne) < 3:
                    continue

                if "Transformer (base model)" in ligne[0]:

                    modeles = ligne[0].splitlines()
                    en_de = ligne[1].splitlines()
                    en_fr = ligne[2].splitlines()

                    if len(modeles) == len(en_de) == len(en_fr):
                        page = fichier.stem.split("_")[1]

                        resultat = [
                            f"Source : page {page}",
                            "| Modèle | BLEU EN-DE | BLEU EN-FR |",
                            "|---|---|---|"
                        ]

                        for modele, de, fr in zip(modeles, en_de, en_fr):
                            resultat.append(
                                f"| {modele} | {de} | {fr} |"
                            )

                        return "\n".join(resultat)

    return rechercher(question, "table")

@lru_cache(maxsize=1)
def charger_clip():
    return SentenceTransformer(
        "sentence-transformers/clip-ViT-B-32"
    )

LEGENDES = {
    "page_3_image_0.png":
        "Figure 1 - Architecture complète du Transformer, encodeur et décodeur. Page 3.",

    "page_4_image_0.png":
        "Figure 2 - Multi-Head Attention. Page 4.",

    "page_4_image_1.png":
        "Figure 2 - Scaled Dot-Product Attention. Page 4.",

    "page_9_schema_0.png":
        "Tableau 3 - Variations du modèle Transformer. Page 9."
}

@tool
def rechercher_images(question: str) -> str:
    """Recherche des images avec CLIP à partir d'une question en anglais."""

    model = charger_clip()

    embedding = model.encode(
        question,
        normalize_embeddings=True
    ).tolist()

    with psycopg2.connect(
        host=os.environ["DB_HOST"],
        port=os.environ["DB_PORT"],
        dbname=os.environ["DB_NAME"],
        user=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"]
    ) as conn:

        with conn.cursor() as cur:

            cur.execute("""
                SELECT image, page
                FROM maintidoc_images
                ORDER BY embedding <=> %s::vector
                LIMIT 4
            """, (str(embedding),))

            resultats = cur.fetchall()

    descriptions = json.loads(
        (BASE / "extracted/descriptions_images.json")
        .read_text(encoding="utf-8")
    )

    mapping = {
        item["image"]: item["description"]
        for item in descriptions
    }

    return "\n\n".join(
        f"Image : {image}\n"
        f"Page : {page}\n"
        f"Référence vérifiée : {LEGENDES.get(image, 'Non renseignée')}\n"
        f"Description automatique : {mapping.get(image, '')}"
        for image, page in resultats
    )