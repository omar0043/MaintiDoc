
import asyncio
import os
import uuid

from client_mcp import appeler_outil
from workflow_maintenance import creer_jeton_approbation


def texte_erreur(e):

    if isinstance(e, BaseExceptionGroup):

        return " ".join(
            texte_erreur(x)
            for x in e.exceptions
        )

    return str(e)


async def verifier_refus(nom, arguments, attendu):

    try:

        await appeler_outil(nom, arguments)

    except Exception as e:

        erreur = texte_erreur(e)

        assert attendu.lower() in erreur.lower(), erreur

        print("OK - Action refusée :", attendu)

    else:

        raise AssertionError(
            "Une action interdite a été autorisée."
        )


async def main():

    brouillon = {
        "equipment_id": "PUMP-001",
        "title": "Test idempotence " + uuid.uuid4().hex[:8],
        "description": "Ticket fictif de test MaintiDoc V3"
    }

    # Test 1 : équipement non autorisé

    await verifier_refus(
        "get_equipment_history",
        {"equipment_id": "PUMP-999"},
        "Accès à cet équipement refusé"
    )

    # Test 2 : absence d'approbation

    await verifier_refus(
        "create_ticket",
        {
            **brouillon,
            "approval_token": ""
        },
        "Jeton d'approbation invalide"
    )

    print("\nBrouillon fictif du test :")
    print(brouillon)

    choix = input(
        "\nApprouver ce ticket de test ? (oui/non) : "
    )

    if choix.strip().lower() != "oui":

        print("Tests de création annulés.")
        return

    token = creer_jeton_approbation(brouillon)

    # Test 3 : modification du contenu approuvé

    await verifier_refus(
        "create_ticket",
        {
            **brouillon,
            "description": "Description modifiée",
            "approval_token": token
        },
        "Le contenu approuvé ne correspond pas"
    )

    # Test 4 : rôle lecture seule

    role_original = os.environ["MAINTIDOC_ROLE"]

    try:

        os.environ["MAINTIDOC_ROLE"] = "lecture"

        await verifier_refus(
            "create_ticket",
            {
                **brouillon,
                "approval_token": token
            },
            "Création de ticket interdite"
        )

    finally:

        os.environ["MAINTIDOC_ROLE"] = role_original

    # Test 5 : idempotence

    arguments = {
        **brouillon,
        "approval_token": token
    }

    premier = await appeler_outil(
        "create_ticket",
        arguments
    )

    second = await appeler_outil(
        "create_ticket",
        arguments
    )

    assert premier["statut"] == "cree"
    assert second["statut"] == "deja_existant"
    assert premier["ticket_id"] == second["ticket_id"]

    print("OK - Idempotence : aucun doublon créé.")

    print("\nTous les tests de sécurité sont réussis !")


if __name__ == "__main__":

    asyncio.run(main())
