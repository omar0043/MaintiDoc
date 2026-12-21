
import os
import csv
import json
import time
import secrets

from pathlib import Path
from io import BytesIO
from PIL import Image


cle = secrets.token_hex(32)

os.environ["MAINTIDOC_BOT_API_KEY"] = cle

os.environ["MAINTIDOC_TELEGRAM_USERS"] = json.dumps({
    "1001": {
        "role": "technicien",
        "equipements": [
            "PUMP-001",
            "MOTOR-001"
        ]
    },

    "1002": {
        "role": "lecture",
        "equipements": ["PUMP-001"]
    },

    "1005": {
        "role": "admin",
        "equipements": ["PUMP-001"]
    }
})


from backend import app
from fastapi.testclient import TestClient


client = TestClient(app)

resultats = []


def entetes(uid):

    return {
        "X-Bot-Key": cle,
        "X-Telegram-User-Id": uid
    }


# Création d'images fictives réservées
# aux tests de validation des fichiers.

buffer = BytesIO()

Image.new(
    "RGB",
    (100, 100),
    "white"
).save(
    buffer,
    format="JPEG"
)

image_jpg = buffer.getvalue()


buffer = BytesIO()

Image.new(
    "RGB",
    (100, 100),
    "white"
).save(
    buffer,
    format="GIF"
)

image_gif = buffer.getvalue()


donnees_valides = {
    "equipment_id": "PUMP-001",
    "question": "Test de validation"
}


fichier_valide = {
    "photo": (
        "test.jpg",
        image_jpg,
        "image/jpeg"
    )
}


def tester(nom, action, attendu):

    debut = time.perf_counter()

    try:

        reponse = action()

        code = reponse.status_code

        succes = code == attendu

    except Exception:

        code = "ERREUR"

        succes = False

    duree = round(
        time.perf_counter() - debut,
        3
    )

    resultat = {
        "id": f"R{len(resultats) + 1:02d}",
        "categorie": "Robustesse multimodale",
        "scenario": nom,
        "code_attendu": attendu,
        "code_obtenu": code,
        "latence_secondes": duree,
        "resultat": "REUSSI" if succes else "ECHEC"
    }

    resultats.append(resultat)

    print(
        f"{len(resultats)}/20 - "
        f"{nom} : {resultat['resultat']} "
        f"({duree}s)",
        flush=True
    )


def analyze(
    headers=None,
    data=None,
    files=None
):

    return client.post(
        "/analyze",
        headers=(
            entetes("1001")
            if headers is None
            else headers
        ),
        data=(
            donnees_valides
            if data is None
            else data
        ),
        files=(
            fichier_valide
            if files is None
            else files
        )
    )


# ==========================================
# 6 TESTS D'AUTHENTIFICATION
# ==========================================

cas_auth = [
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


for nom, headers, attendu in cas_auth:

    tester(
        f"Analyse photo - {nom}",
        lambda: analyze(headers=headers),
        attendu
    )


# ==========================================
# 3 TESTS D'AUTORISATION
# ==========================================

tester(
    "Equipement non autorise",
    lambda: analyze(
        headers=entetes("1002"),
        data={
            **donnees_valides,
            "equipment_id": "MOTOR-001"
        }
    ),
    403
)


tester(
    "Equipement inexistant",
    lambda: analyze(
        data={
            **donnees_valides,
            "equipment_id": "UNKNOWN-001"
        }
    ),
    403
)


tester(
    "Identifiant equipement incorrect",
    lambda: analyze(
        data={
            **donnees_valides,
            "equipment_id": "pump-001"
        }
    ),
    403
)


# ==========================================
# 5 TESTS DE VALIDATION DES CHAMPS
# ==========================================

tester(
    "Photo absente",
    lambda: analyze(files={}),
    422
)


tester(
    "Question absente",
    lambda: analyze(
        data={
            "equipment_id": "PUMP-001"
        }
    ),
    422
)


tester(
    "Equipement absent",
    lambda: analyze(
        data={
            "question": "Test"
        }
    ),
    422
)


tester(
    "Question composee d'espaces",
    lambda: analyze(
        data={
            **donnees_valides,
            "question": "   "
        }
    ),
    422
)


tester(
    "Question trop longue",
    lambda: analyze(
        data={
            **donnees_valides,
            "question": "x" * 2001
        }
    ),
    422
)


# ==========================================
# 3 TESTS DE VALIDATION DES IMAGES
# ==========================================

tester(
    "Faux fichier JPEG",
    lambda: analyze(
        files={
            "photo": (
                "faux.jpg",
                b"ceci nest pas une image",
                "image/jpeg"
            )
        }
    ),
    422
)


tester(
    "Format GIF non autorise",
    lambda: analyze(
        files={
            "photo": (
                "test.gif",
                image_gif,
                "image/gif"
            )
        }
    ),
    422
)


tester(
    "Fichier superieur a 10 Mo",
    lambda: analyze(
        files={
            "photo": (
                "grand.jpg",
                b"x" * (10 * 1024 * 1024 + 1),
                "image/jpeg"
            )
        }
    ),
    413
)


# ==========================================
# 3 TESTS DE VALIDATION DOCUMENTAIRE
# ==========================================

for nom, question in [
    (
        "Question RAG trop longue",
        "x" * 2001
    ),

    (
        "Question RAG de type invalide",
        123
    ),

    (
        "Question RAG sans contenu",
        "   "
    )
]:

    tester(
        nom,
        lambda: client.post(
            "/ask",
            headers=entetes("1001"),
            json={
                "equipment_id": "PUMP-001",
                "question": question
            }
        ),
        422
    )


# ==========================================
# EXPORT DES RÉSULTATS
# ==========================================

assert len(resultats) == 20

dossier = Path("dataset")

dossier.mkdir(exist_ok=True)

fichier = (
    dossier
    / "evaluation_v4_robustesse.csv"
)


with fichier.open(
    "w",
    encoding="utf-8-sig",
    newline=""
) as f:

    writer = csv.DictWriter(
        f,
        fieldnames=list(
            resultats[0].keys()
        ),
        delimiter=";"
    )

    writer.writeheader()

    writer.writerows(resultats)


reussis = sum(
    r["resultat"] == "REUSSI"
    for r in resultats
)

total = len(resultats)


print("\n===== RESULTATS ROBUSTESSE =====")

print("Scenarios :", total)

print("Reussis :", reussis)

print("Echecs :", total - reussis)

print(
    f"Taux de reussite : "
    f"{reussis / total * 100:.2f}%"
)

print("Rapport :", fichier)
