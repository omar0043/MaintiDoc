import re

from reranker import reranker


def separer_passages(contenu):

    # Séparation des résultats en conservant leurs références

    passages = re.split(
        r"(?im)^(?=Page[ \t]+\d+[ \t]*$|"
        r"Image[ \t]*:|"
        r"Document[ \t]*:|"
        r"Source[ \t]*:[ \t]*page[ \t]+\d+)",
        contenu
    )

    return [
        passage.strip()
        for passage in passages
        if passage.strip()
    ]


def fusionner_sources(
    question,
    outils,
    question_images=None,
    top_k=5
):

    candidats = []

    for type_source, outil in outils.items():

        requete = question

        if type_source == "image" and question_images:
            requete = question_images

        contenu = outil.invoke({
            "question": requete
        })

        if not isinstance(contenu, str):
            continue

        if not contenu.strip():
            continue

        if contenu.strip().lower().startswith("aucune"):
            continue

        passages = separer_passages(contenu)

        print(
            f"{type_source} : {len(passages)} candidats",
            flush=True
        )

        for passage in passages:

            candidats.append(
                f"Type : {type_source}\n{passage}"
            )

    # Suppression des doublons exacts

    candidats = list(dict.fromkeys(candidats))

    print(
        "Total des candidats :", len(candidats),
        flush=True
    )

    # Reclassement global

    resultats = reranker(
        question,
        candidats,
        top_k=top_k
    )

    print("\nRésultats après fusion :", flush=True)

    for passage, score in resultats:

        print(f"Score : {score:.4f}")
        print(passage[:250])
        print("-" * 40)

    return "\n\n".join(
        passage for passage, score in resultats
    )


if __name__ == "__main__":

    from outils import (
        rechercher_texte,
        rechercher_tableaux,
        rechercher_images
    )

    outils = {
        "text": rechercher_texte,
        "table": rechercher_tableaux,
        "image": rechercher_images
    }

    resultat = fusionner_sources(
        question="Explique l'architecture du Transformer.",
        outils=outils,
        question_images="Transformer model architecture",
        top_k=5
    )

    print(resultat)