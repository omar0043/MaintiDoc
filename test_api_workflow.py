
import os
import uuid

from fastapi.testclient import TestClient
from backend import app


client = TestClient(app)

cle = os.environ["MAINTIDOC_BOT_API_KEY"]


def entetes(utilisateur):

    return {
        "X-Bot-Key": cle,
        "X-Telegram-User-Id": utilisateur
    }


technicien = entetes("1001")
lecteur = entetes("1002")


def verifier(reponse, code):

    assert reponse.status_code == code, (
        reponse.status_code,
        reponse.json()
    )

    return reponse.json()


def lire_tickets():

    resultat = verifier(
        client.get(
            "/tickets/PUMP-001",
            headers=technicien
        ),
        200
    )

    return {
        ticket["id"]
        for ticket in resultat["tickets"]
    }


def creer_brouillon():

    reponse = client.post(
        "/drafts",
        headers=technicien,
        json={
            "equipment_id": "PUMP-001",
            "demande": (
                "Signalement fictif de test API "
                + uuid.uuid4().hex[:8]
            )
        }
    )

    return verifier(reponse, 200)


# TEST 1 : rôle lecture

verifier(
    client.post(
        "/drafts",
        headers=lecteur,
        json={
            "equipment_id": "PUMP-001",
            "demande": "Test accès interdit"
        }
    ),
    403
)

print("OK - Création interdite au rôle lecture")


# TEST 2 : création d'un brouillon

avant = lire_tickets()

resultat = creer_brouillon()

draft_id = resultat["draft_id"]

assert resultat["statut"] == "en_attente_validation"

assert lire_tickets() == avant

print("OK - Brouillon généré sans création de ticket")


# TEST 3 : approbation par un autre utilisateur

verifier(
    client.post(
        f"/drafts/{draft_id}/approve",
        headers=lecteur
    ),
    404
)

print("OK - Approbation d'un autre utilisateur refusée")


# TEST 4 : annulation

resultat = verifier(
    client.post(
        f"/drafts/{draft_id}/cancel",
        headers=technicien
    ),
    200
)

assert resultat["statut"] == "annule"

assert lire_tickets() == avant

print("OK - Annulation sans création de ticket")


# TEST 5 : approbation explicite

resultat = creer_brouillon()

draft_id = resultat["draft_id"]

print("\nBrouillon à vérifier :")
print(resultat["brouillon"])

choix = input(
    "\nApprouver ce ticket fictif ? (oui/non) : "
)

if choix.strip().lower() != "oui":

    resultat = verifier(
        client.post(
            f"/drafts/{draft_id}/cancel",
            headers=technicien
        ),
        200
    )

    assert resultat["statut"] == "annule"

    print("Test d'approbation non exécuté.")
    raise SystemExit(0)


resultat = verifier(
    client.post(
        f"/drafts/{draft_id}/approve",
        headers=technicien
    ),
    200
)

assert resultat["statut"] == "cree"

print("OK - Ticket créé :", resultat["ticket_id"])

apres = lire_tickets()

assert resultat["ticket_id"] in apres

assert len(apres - avant) == 1

print("OK - Persistance du ticket")


# TEST 6 : nouvelle approbation du même brouillon

verifier(
    client.post(
        f"/drafts/{draft_id}/approve",
        headers=technicien
    ),
    404
)

assert lire_tickets() == apres

print("OK - Aucun doublon créé")

print("\nTous les tests du workflow API sont réussis !")
