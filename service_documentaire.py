
from pathlib import Path
from functools import lru_cache
from threading import Lock
from io import BytesIO

from PIL import Image, ImageOps, UnidentifiedImageError

import ollama


BASE = Path(__file__).resolve().parent

DOCUMENTS = {
    "PUMP-001": (
        BASE / "data" / "maintenance"
        / "pompes" / "maintenance_pompes.pdf"
    ),
    "MOTOR-001": (
        BASE / "data" / "maintenance"
        / "moteurs" / "maintenance_moteurs.pdf"
    )
}

verrou_rag = Lock()


# ==================================================
# CHARGEMENT ET INDEXATION DES DOCUMENTS
# ==================================================

@lru_cache(maxsize=2)
def charger_agent(equipment_id):

    from ingestion import indexer_pdf
    from agent_rag import creer_agent_document

    chemin = DOCUMENTS[equipment_id]

    if not chemin.is_file():

        raise FileNotFoundError(
            "Document technique indisponible."
        )

    index, stats = indexer_pdf(
        chemin.read_bytes(),
        chemin.name
    )

    agent_document = creer_agent_document(
        index,
        stats["image_store"]
    )

    return agent_document, stats["pages"]


# ==================================================
# RECHERCHE DOCUMENTAIRE
# ==================================================

def repondre_document(equipment_id, question):

    from agent_rag import repondre_structuree

    with verrou_rag:

        agent_document, nb_pages = charger_agent(
            equipment_id
        )

        resultat = repondre_structuree(
            agent_document,
            question
        ).model_dump()

    document = DOCUMENTS[equipment_id].name

    citations = []
    pages_vues = set()

    for citation in resultat["citations"]:

        page = citation["page"]

        if (
            citation["document"] == document
            and 1 <= page <= nb_pages
            and page not in pages_vues
        ):

            citations.append(citation)
            pages_vues.add(page)

    resultat["citations"] = citations

    if (
        resultat["statut"] == "repondue"
        and not citations
    ):

        resultat["statut"] = "sources_insuffisantes"

        resultat["reponse"] = (
            "Aucune référence documentaire vérifiable."
        )

    return resultat


# ==================================================
# ANALYSE DES PHOTOGRAPHIES
# ==================================================

def analyser_photo_document(
    equipment_id,
    question,
    contenu
):

    if len(contenu) > 10 * 1024 * 1024:

        raise ValueError(
            "Photographie trop volumineuse."
        )

    try:

        with Image.open(BytesIO(contenu)) as image:

            if image.format not in ("JPEG", "PNG"):

                raise ValueError(
                    "Format d'image non accepté."
                )

            if image.width * image.height > 20000000:

                raise ValueError(
                    "Dimensions d'image excessives."
                )

            image = ImageOps.exif_transpose(image)
            image = image.convert("RGB")
            image.thumbnail((768, 768))

            buffer = BytesIO()

            image.save(buffer, format="JPEG")

            image_bytes = buffer.getvalue()

    except (
        UnidentifiedImageError,
        OSError,
        Image.DecompressionBombError
    ):

        raise ValueError("Photographie invalide.")

    resultat = ollama.Client(
        timeout=240
    ).chat(
        model="qwen2.5vl:3b",
        messages=[{
            "role": "user",
            "content": """
Analyse cet équipement industriel.

Décris uniquement les composants visibles.
N'invente pas la marque.
Ne confirme aucune panne à partir de la seule image.
Indique les incertitudes.
Réponds en français.
""",
            "images": [image_bytes]
        }],
        options={
            "temperature": 0,
            "num_predict": 120
        }
    )

    observations = resultat.message.content

    question_rag = f"""
Question du technicien :
{question}

Observations visuelles non vérifiées :
{observations}

Recherche les informations correspondantes
dans le document technique.

Distingue les observations visuelles
des informations documentaires.

Ne confirme aucun diagnostic non vérifié.
"""

    reponse = repondre_document(
        equipment_id,
        question_rag
    )

    return {
        "observations": observations,
        "documentaire": reponse
    }
