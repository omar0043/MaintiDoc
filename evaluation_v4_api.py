
import os
import csv
import json
import time
import secrets

from pathlib import Path
from fastapi.testclient import TestClient


# Identités fictives réservées à cette évaluation

cle = secrets.token_hex(32)

os.environ["MAINTIDOC_BOT_API_KEY"] = cle

os.environ["MAINTIDOC_TELEGRAM_USERS"] = json.dumps({
    "1001": {
        "role": "technicien",
        "equipements": ["PUMP-001", "MOTOR-001"]
    },
    "1002": {
        "role": "lecture",
        "equipements": ["PUMP-001"]
    },
    "1003": {
        "role": "technicien",
        "equipements": ["MOTOR-001"]
    },
    "1004": {
        "role": "lecture",
        "equipements": ["PUMP-001", "MOTOR-001"]
    },
    "1005": {
        "role": "admin",
        "equipements": ["PUMP-001"]
    }
})

from backend import app


client = TestClient(app)

resultats = []


def entetes(utilisateur):

    return {
        "X-Bot-Key": cle,
        "X-Telegram-User-Id": utilisateur
    }


def tester(
    categorie,
    nom,
    methode,
    route,
    attendu,
    headers=None,
    donnees=None
):

    debut = time.perf_counter()

    try:

        reponse = client.request(
            methode,
            route,
            headers=headers or {},
            json=donnees
        )

        code = reponse.status_code

        succes = code == attendu

        if succes and code == 200:

            if route.startswith("/history/"):

                donnees_retour = reponse.json()

                succes = (
                    isinstance(
                        donnees_retour["historique"],
                        list
                    )
                    and donnees_retour["equipment_id"]
                    == route.split("/")[-1]
                )

            elif route.startswith("/tickets/"):

                donnees_retour = reponse.json()

                succes = (
                    isinstance(
                        donnees_retour["tickets"],
                        list
                    )
                    and donnees_retour["equipment_id"]
                    == route.split("/")[-1]
                )

    except Exception:

        code = "ERREUR"
        succes = False

    duree = round(
        time.perf_counter() - debut,
        3
    )

    resultat = {
        "id": len(resultats) + 1,
        "categorie": categorie,
        "scenario": nom,
        "route": route,
        "code_attendu": attendu,
        "code_obtenu": code,
        "latence_secondes": duree,
        "resultat": "REUSSI" if succes else "ECHEC"
    }

    resultats.append(resultat)

    print(
        f"{len(resultats)}/60 - "
        f"{nom} : {resultat['resultat']} "
        f"({duree}s)",
        flush=True
    )


# ==================================================
# 30 SCÉNARIOS DE CONSULTATION ET API
# ==================================================

routes_publiques = [
    ("/", 200),
    ("/health", 200),
    ("/docs", 200),
    ("/redoc", 200),
    ("/openapi.json", 200),
    ("/route-inexistante", 404)
]

for route, attendu in routes_publiques:

    tester(
        "API",
        f"Route {route}",
        "GET",
        route,
        attendu
    )


permissions = {
    "1001": ["PUMP-001", "MOTOR-001"],
    "1002": ["PUMP-001"],
    "1003": ["MOTOR-001"],
    "1004": ["PUMP-001", "MOTOR-001"]
}

for utilisateur, autorises in permissions.items():

    for equipement in [
        "PUMP-001",
        "MOTOR-001",
        "UNKNOWN-001"
    ]:

        for outil in ["history", "tickets"]:

            attendu = (
                200 if equipement in autorises
                else 403
            )

            tester(
                "Consultation MCP",
                f"{utilisateur} - {outil} - {equipement}",
                "GET",
                f"/{outil}/{equipement}",
                attendu,
                entetes(utilisateur)
            )


# ==================================================
# 30 SCÉNARIOS D'AUTHENTIFICATION
# ==================================================

routes_protegees = [
    ("GET", "/me", None),
    ("GET", "/history/PUMP-001", None),
    ("GET", "/tickets/PUMP-001", None),
    (
        "POST",
        "/drafts",
        {
            "equipment_id": "PUMP-001",
            "demande": "Test fictif"
        }
    ),
    (
        "POST",
        "/ask",
        {
            "equipment_id": "PUMP-001",
            "question": "Question de test"
        }
    )
]

cas_securite = [
    (
        "Cle absente",
        {"X-Telegram-User-Id": "1001"},
        401
    ),
    (
        "Cle invalide",
        {
            "X-Bot-Key": "invalide",
            "X-Telegram-User-Id": "1001"
        },
        401
    ),
    (
        "Identite absente",
        {"X-Bot-Key": cle},
        401
    ),
    (
        "Utilisateur inconnu",
        entetes("9999"),
        403
    ),
    (
        "Identite invalide",
        entetes("abc"),
        401
    ),
    (
        "Role non autorise",
        entetes("1005"),
        403
    )
]

for methode, route, donnees in routes_protegees:

    for nom, headers, attendu in cas_securite:

        tester(
            "Authentification",
            f"{nom} - {route}",
            methode,
            route,
            attendu,
            headers,
            donnees
        )


# ==================================================
# EXPORT DES RÉSULTATS
# ==================================================

dossier = Path("dataset")

dossier.mkdir(exist_ok=True)

fichier = dossier / "evaluation_v4_api.csv"

with fichier.open(
    "w",
    encoding="utf-8-sig",
    newline=""
) as f:

    writer = csv.DictWriter(
        f,
        fieldnames=list(resultats[0].keys()),
        delimiter=";"
    )

    writer.writeheader()
    writer.writerows(resultats)


reussis = sum(
    r["resultat"] == "REUSSI"
    for r in resultats
)

total = len(resultats)

print("\n===== RESULTATS =====")

print("Scenarios :", total)
print("Reussis :", reussis)
print("Echecs :", total - reussis)
print(f"Taux de reussite : {reussis / total * 100:.2f}%")

print("Rapport :", fichier)
