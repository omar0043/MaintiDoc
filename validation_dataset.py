import csv
import os
import random
import streamlit as st

from pathlib import Path

BASE = Path(__file__).resolve().parent

SOURCE = BASE / "dataset" / "dataset_prevalidation.csv"
OUTPUT = BASE / "dataset" / "dataset_annotations.csv"

st.set_page_config(
    page_title="MaintiDoc - Validation",
    layout="wide"
)

st.title("MaintiDoc — Validation rapide du dataset")


def lire_csv(fichier):
    with fichier.open(encoding="utf-8-sig", newline="") as f:

        reader = csv.DictReader(f, delimiter=";")

        reader.fieldnames = [
            nom.replace("\ufeff", "").strip()
            for nom in reader.fieldnames
        ]

        return list(reader)


def identifiant(row):
    return row["question_id"], row["passage_id"]


def charger():
    donnees = lire_csv(SOURCE)

    # Conservation des anciennes validations
    if OUTPUT.exists():
        anciennes = {
            identifiant(r): r
            for r in lire_csv(OUTPUT)
        }

        for row in donnees:
            ancienne = anciennes.get(identifiant(row))

            if ancienne:
                for colonne in [
                    "question",
                    "statut_validation",
                    "label_final",
                    "commentaire"
                ]:
                    if colonne in ancienne:
                        row[colonne] = ancienne[colonne]

    return donnees


def sauvegarder(donnees):
    temporaire = OUTPUT.with_suffix(".tmp")

    with temporaire.open(
        "w", encoding="utf-8-sig", newline=""
    ) as f:

        writer = csv.DictWriter(
            f,
            fieldnames=list(donnees[0].keys()),
            delimiter=";"
        )

        writer.writeheader()
        writer.writerows(donnees)

    os.replace(temporaire, OUTPUT)


def est_prioritaire(row):
    return (
        row.get("priorite_controle") == "haute"
        or row.get("priorite") in ["haute", "exclusion"]
    )


def suggestion(row):

    if row["statut_validation"] == "exclu":
        return 3

    label = (
        row.get("label_final")
        or row.get("label_relecture_IA")
        or row.get("suggestion_reranker")
        or row.get("label_propose")
    )

    if str(label) in ["1", "1.0"]:
        return 1

    if str(label) in ["0", "0.0"]:
        return 2

    return 0


donnees = charger()

ids = sorted({
    int(r["question_id"])
    for r in donnees
})

valides = sum(
    r["statut_validation"] == "valide"
    for r in donnees
)

exclus = sum(
    r["statut_validation"] == "exclu"
    for r in donnees
)

col1, col2, col3, col4 = st.columns(4)

col1.metric("Total", len(donnees))
col2.metric("Validés", valides)
col3.metric("Exclus", exclus)
col4.metric("Restants", len(donnees) - valides - exclus)

st.progress((valides + exclus) / len(donnees))

restants = [
    qid for qid in ids
    if any(
        int(r["question_id"]) == qid
        and r["statut_validation"] not in ["valide", "exclu"]
        for r in donnees
    )
]

prioritaires = [
    qid for qid in ids
    if any(
        int(r["question_id"]) == qid
        and est_prioritaire(r)
        for r in donnees
    )
]

normaux = [
    qid for qid in ids
    if qid not in prioritaires
]

echantillon = random.Random(42).sample(
    normaux, min(30, len(normaux))
)

mode = st.sidebar.radio(
    "Mode de validation",
    [
        "Questions prioritaires",
        "Échantillon de contrôle",
        "Toutes les questions restantes"
    ]
)

if mode == "Questions prioritaires":
    selection = [
        q for q in restants
        if q in prioritaires
    ]

elif mode == "Échantillon de contrôle":
    selection = [
        q for q in restants
        if q in echantillon
    ]

else:
    selection = restants

st.sidebar.write(
    f"Questions à contrôler : {len(selection)}"
)

if not selection:
    st.success("Toutes les questions de ce mode sont traitées.")
    st.stop()

question_id = st.selectbox(
    "Question à vérifier",
    selection
)

groupe = [
    r for r in donnees
    if int(r["question_id"]) == question_id
]

with st.form(key=f"validation_{question_id}"):

    question = st.text_area(
        "Question",
        value=groupe[0]["question"]
    )

    exclure_question = st.checkbox(
        "Exclure toute cette question"
    )

    decisions = []

    for i, row in enumerate(groupe):

        st.divider()
        st.subheader(f"Passage {i + 1}")

        st.caption(
            f"Source : {row['source']} — Page : {row['page']}"
        )

        if est_prioritaire(row):
            st.warning("Priorité haute : vérifier attentivement")
        else:
            st.success("Priorité normale")

        st.write(row["passage"])

        st.write("Label initial :", row["label_propose"])

        st.write(
            "Suggestion reranker :",
            row.get("suggestion_reranker", "")
        )

        st.write(
            "Score reranker :",
            row.get("score_reranker", "")
        )

        st.caption(row.get("motif_relecture", ""))

        decision = st.radio(
            "Décision finale",
            [
                "À vérifier",
                "1 - Pertinent",
                "0 - Non pertinent",
                "Exclure"
            ],
            index=suggestion(row),
            key=f"label_{question_id}_{i}"
        )

        decisions.append(decision)

    confirmer = st.checkbox(
        "J'ai vérifié les passages et mes décisions."
    )

    if st.form_submit_button("Enregistrer et continuer"):

        if not confirmer:
            st.warning("Confirme la vérification.")

        elif not exclure_question and (
            not question.strip()
            or "À vérifier" in decisions
            or "1 - Pertinent" not in decisions
        ):
            st.warning(
                "Conserve au moins un passage pertinent "
                "ou exclus la question."
            )

        else:

            for row, decision in zip(groupe, decisions):

                row["question"] = question.strip()

                if exclure_question or decision == "Exclure":
                    row["statut_validation"] = "exclu"
                    row["label_final"] = ""

                else:
                    row["statut_validation"] = "valide"
                    row["label_final"] = decision[0]

            sauvegarder(donnees)

            st.rerun()