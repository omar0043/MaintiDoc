
import asyncio
import sys
import os
import json

from pathlib import Path
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


BASE = Path(__file__).resolve().parent



def parametres_serveur(identite=None):

    variables = [
        "MAINTIDOC_USER_ID",
        "MAINTIDOC_ROLE",
        "MAINTIDOC_EQUIPMENT_IDS",
        "MAINTIDOC_APPROVAL_SECRET"
    ]

    environnement = {
        cle: os.environ[cle]
        for cle in variables
        if cle in os.environ
    }

    if identite is not None:

        environnement.update({
            "MAINTIDOC_USER_ID": identite["user_id"],
            "MAINTIDOC_ROLE": identite["role"],
            "MAINTIDOC_EQUIPMENT_IDS": ",".join(
                identite["equipements"]
            )
        })

    return StdioServerParameters(
        command=sys.executable,
        args=[str(BASE / "serveur_mcp.py")],
        env=environnement
    )



async def lister_outils():

    async with stdio_client(
        parametres_serveur()
    ) as (lecture, ecriture):

        async with ClientSession(
            lecture, ecriture
        ) as session:

            await session.initialize()

            resultat = await session.list_tools()

            return [
                outil.name
                for outil in resultat.tools
            ]


async def appeler_outil(nom, arguments, identite=None):
    async with stdio_client(
        parametres_serveur(identite)
    ) as (lecture, ecriture):

        async with ClientSession(
            lecture, ecriture
        ) as session:

            await session.initialize()

            resultat = await session.call_tool(
                nom,
                arguments
            )

            textes = [
                element.text
                for element in resultat.content
                if hasattr(element, "text")
            ]

            if resultat.isError:
                raise RuntimeError("\n".join(textes))

            structure = getattr(
                resultat,
                "structuredContent",
                None
            )

            if structure is not None:

                if isinstance(structure, dict):

                    return structure.get("result", structure)

                return structure

            donnees = []

            for texte in textes:

                try:
                    donnees.append(json.loads(texte))
                except json.JSONDecodeError:
                    donnees.append(texte)

            if len(donnees) == 1:
                return donnees[0]

            return donnees


async def main():

    print("Outils MCP disponibles :")
    print(await lister_outils())

    print("\nHistorique de PUMP-001 :")

    historique = await appeler_outil(
        "get_equipment_history",
        {"equipment_id": "PUMP-001"}
    )

    print(json.dumps(
        historique,
        ensure_ascii=False,
        indent=2
    ))

    print("\nTickets ouverts :")

    tickets = await appeler_outil(
        "get_open_tickets",
        {"equipment_id": "PUMP-001"}
    )

    print(json.dumps(
        tickets,
        ensure_ascii=False,
        indent=2
    ))


if __name__ == "__main__":

    asyncio.run(main())
