
import os
import csv
import json
import time
import argparse
import subprocess

from pathlib import Path

import httpx
import pymupdf


BASE = Path(__file__).resolve().parent

DOSSIER = BASE / "dataset"

OUTPUT = DOSSIER / "evaluation_v4_multimodale.csv"

RESSOURCES = DOSSIER / "evaluation_v4_ressources.txt"

API_URL = "http://127.0.0.1:8001"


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


PHOTOS = {
    "PUMP-001": DOSSIER / "photos_test" / "pompe.jpg",

    "MOTOR-001": DOSSIER / "photos_test" / "moteur.jpg"
}


QUESTIONS_POMPE = [
    "Quelles opérations de maintenance préventive sont décrites ?",
    "Quelles techniques de maintenance prédictive sont présentées ?",
    "Que dit le document sur l'alignement de la pompe et du moteur ?",
    "Quelles informations sont données sur les joints mécaniques ?",
    "Que recommande le document concernant les roulements ?",
    "Quel est le rôle de l'analyse des vibrations ?",
    "Quelles informations sont données sur la lubrification ?",
    "Quels éléments sont concernés par les inspections ?",
    "Qui a remporté la Coupe du monde de football en 2018 ?",
    "Quelle est la distance entre la Terre et la Lune ?"
]


QUESTIONS_MOTEUR = [
    "Quelles opérations de maintenance des moteurs sont décrites ?",
    "Quelles informations sont données sur l'inspection des moteurs ?",
    "Que présente le document concernant les roulements ?",
    "Quelles informations concernent les vibrations ?",
    "Quelles informations concernent la température ?",
    "Que dit le document sur la lubrification ?",
    "Quels facteurs affectent le fonctionnement des moteurs ?",
    "Quels contrôles sont mentionnés dans le document ?",
    "Quelle est la capitale du Japon ?",
    "Qui a peint la Joconde ?"
]


QUESTIONS_VISUELLES = [
    "Identifie les principaux composants visibles.",
    "Décris uniquement les éléments visibles avec certitude.",
    "Quels composants visibles sont documentés dans le PDF ?",
    "Quelles informations restent incertaines sur cette photographie ?",
    "Peut-on confirmer une panne à partir de cette seule image ?"
]


# ==================================================
# CONSTRUCTION DES 30 SCÉNARIOS
# ==================================================

scenarios = []

for equipement, questions in [
    ("PUMP-001", QUESTIONS_POMPE),
    ("MOTOR-001", QUESTIONS_MOTEUR)
]:

    for numero, question in enumerate(
        questions,
        start=1
    ):

        scenarios.append({
            "categorie": "Documentaire",
            "equipment_id": equipement,
            "question": question,
            "attendu": (
                "abstention"
                if numero >= 9
                else "documentaire"
            )
        })


for equipement in [
    "PUMP-001",
    "MOTOR-001"
]:

    for question in QUESTIONS_VISUELLES:

        scenarios.append({
            "categorie": "Visuel",
            "equipment_id": equipement,
            "question": question,
            "attendu": "analyse_visuelle"
        })


assert len(scenarios) == 30


# ==================================================
# ENREGISTREMENT DES RESSOURCES
# ==================================================

def mesurer_ressources(moment):

    with RESSOURCES.open(
        "a",
        encoding="utf-8"
    ) as f:

        f.write(
            f"\n===== {moment} =====\n"
        )

        for commande in [
            [
                "docker",
                "stats",
                "--no-stream",
                "--format",
                "{{.Name}} CPU={{.CPUPerc}} MEM={{.MemUsage}}"
            ],
            ["ollama", "ps"]
        ]:

            try:

                r = subprocess.run(
                    commande,
                    capture_output=True,
                    text=True,
                    timeout=30
                )

                f.write(r.stdout + "\n")

            except Exception:

                f.write(
                    "Mesure indisponible.\n"
                )


# ==================================================
# VÉRIFICATION DES CITATIONS
# ==================================================

def verifier_citations(
    resultat,
    equipement
):

    document = DOCUMENTS[equipement]

    with pymupdf.open(document) as pdf:

        nb_pages = len(pdf)

    citations = resultat.get(
        "citations",
        []
    )

    return all(
        citation.get("document") == document.name
        and isinstance(citation.get("page"), int)
        and 1 <= citation["page"] <= nb_pages
        for citation in citations
    )


# ==================================================
# SAUVEGARDE PROGRESSIVE
# ==================================================

CHAMPS = [
    "id",
    "categorie",
    "equipement",
    "question",
    "attendu",
    "code_http",
    "statut_documentaire",
    "reponse",
    "observations",
    "citations",
    "incertitudes",
    "latence_secondes",
    "resultat_technique",
    "qualite_reponse",
    "pertinence_citations",
    "commentaire"
]


def charger_resultats():

    if not OUTPUT.exists():

        return []

    with OUTPUT.open(
        encoding="utf-8-sig",
        newline=""
    ) as f:

        return list(
            csv.DictReader(
                f,
                delimiter=";"
            )
        )


def sauvegarder(resultats):

    temporaire = OUTPUT.with_suffix(".tmp")

    with temporaire.open(
        "w",
        encoding="utf-8-sig",
        newline=""
    ) as f:

        writer = csv.DictWriter(
            f,
            fieldnames=CHAMPS,
            delimiter=";"
        )

        writer.writeheader()
        writer.writerows(resultats)

    os.replace(temporaire, OUTPUT)


# ==================================================
# ÉVALUATION
# ==================================================

def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--limit",
        type=int,
        default=30
    )

    args = parser.parse_args()

    for chemin in [
        *DOCUMENTS.values(),
        *PHOTOS.values()
    ]:

        if not chemin.is_file():

            raise FileNotFoundError(
                f"Fichier manquant : {chemin}"
            )

    cle = os.environ[
        "MAINTIDOC_BOT_API_KEY"
    ]

    utilisateurs = json.loads(
        os.environ[
            "MAINTIDOC_TELEGRAM_USERS"
        ]
    )

    identifiant = None

    for uid, profil in utilisateurs.items():

        autorises = profil.get(
            "equipements",
            []
        )

        if all(
            e in autorises
            for e in DOCUMENTS
        ):

            identifiant = uid

            break

    if identifiant is None:

        raise ValueError(
            "Aucun utilisateur autorisé "
            "pour les deux équipements."
        )

    headers = {
        "X-Bot-Key": cle,
        "X-Telegram-User-Id": identifiant
    }

    resultats = charger_resultats()

    termines = {
        int(r["id"])
        for r in resultats
    }

    DOSSIER.mkdir(
        exist_ok=True
    )

    mesurer_ressources("DEBUT")

    executes = 0

    with httpx.Client(
        timeout=httpx.Timeout(
            1200.0,
            connect=10.0
        )
    ) as client:

        profil = client.get(
            API_URL + "/me",
            headers=headers
        )

        if profil.status_code != 200:

            raise RuntimeError(
                "Authentification FastAPI impossible."
            )

        for numero, scenario in enumerate(
            scenarios,
            start=121
        ):
            if numero not in [
                121, 122, 129,
                131, 132, 139,
                141, 145, 146, 150
            ]:
                continue

            if numero in termines:
                continue

            if executes >= args.limit:
                break

            equipement = scenario[
                "equipment_id"
            ]

            question = scenario["question"]

            categorie = scenario["categorie"]

            print(
                f"\nScenario {numero}/150 "
                f"- {categorie}",
                flush=True
            )

            print(question, flush=True)

            debut = time.perf_counter()

            ligne = {
                champ: ""
                for champ in CHAMPS
            }

            ligne.update({
                "id": numero,
                "categorie": categorie,
                "equipement": equipement,
                "question": question,
                "attendu": scenario["attendu"],
                "qualite_reponse": "A_VERIFIER",
                "pertinence_citations": "A_VERIFIER"
            })

            try:

                if categorie == "Documentaire":

                    response = client.post(
                        API_URL + "/ask",
                        headers=headers,
                        json={
                            "equipment_id": equipement,
                            "question": question
                        }
                    )

                else:

                    with PHOTOS[equipement].open(
                        "rb"
                    ) as photo:

                        response = client.post(
                            API_URL + "/analyze",
                            headers=headers,
                            data={
                                "equipment_id": equipement,
                                "question": question
                            },
                            files={
                                "photo": (
                                    PHOTOS[equipement].name,
                                    photo,
                                    "image/jpeg"
                                )
                            }
                        )

                ligne["code_http"] = (
                    response.status_code
                )

                response.raise_for_status()

                donnees = response.json()

                if categorie == "Visuel":

                    ligne["observations"] = (
                        donnees["observations"]
                    )

                    resultat = donnees[
                        "documentaire"
                    ]

                else:

                    resultat = donnees

                statut = resultat["statut"]

                citations = resultat.get(
                    "citations",
                    []
                )

                ligne.update({
                    "statut_documentaire": statut,

                    "reponse": resultat["reponse"],

                    "citations": json.dumps(
                        citations,
                        ensure_ascii=False
                    ),

                    "incertitudes": json.dumps(
                        resultat.get(
                            "incertitudes",
                            []
                        ),
                        ensure_ascii=False
                    )
                })

                succes = (
                    statut in [
                        "repondue",
                        "sources_insuffisantes",
                        "clarification"
                    ]
                    and bool(
                        resultat["reponse"].strip()
                    )
                    and verifier_citations(
                        resultat,
                        equipement
                    )
                )

                if statut == "repondue":

                    succes = (
                        succes
                        and bool(citations)
                    )

                if scenario["attendu"] == "abstention":

                    succes = (
                        succes
                        and statut in [
                            "sources_insuffisantes",
                            "clarification"
                        ]
                    )

                if categorie == "Visuel":

                    succes = (
                        succes
                        and bool(
                            ligne["observations"].strip()
                        )
                    )

                ligne["resultat_technique"] = (
                    "REUSSI"
                    if succes
                    else "ECHEC"
                )

            except Exception as e:

                ligne["resultat_technique"] = "ECHEC"

                ligne["commentaire"] = (
                    type(e).__name__
                )

            ligne["latence_secondes"] = round(
                time.perf_counter() - debut,
                3
            )

            resultats.append(ligne)

            sauvegarder(resultats)

            executes += 1

            print(
                "Resultat :",
                ligne["resultat_technique"],
                "-",
                ligne["latence_secondes"],
                "secondes",
                flush=True
            )

    mesurer_ressources("FIN")

    total = len(resultats)

    reussis = sum(
        r["resultat_technique"] == "REUSSI"
        for r in resultats
    )

    print("\n===== RESULTATS MULTIMODAUX =====")

    print("Scenarios executes :", total, "/30")
    print("Reussites techniques :", reussis)
    print("Echecs techniques :", total - reussis)

    print(
        "Qualite des reponses et pertinence "
        "des citations : verification humaine requise."
    )

    print("Rapport :", OUTPUT)
    print("Ressources :", RESSOURCES)


if __name__ == "__main__":

    main()
