
import sqlite3
import os
import json
import hmac
import hashlib
import base64
import time
import uuid

from pathlib import Path
from contextlib import closing
from mcp.server.fastmcp import FastMCP


mcp = FastMCP("MaintiDoc-Maintenance")

DB_PATH = (
    Path(__file__).resolve().parent
    / "data"
    / "maintenance"
    / "maintenance_demo.sqlite3"
)


# Initialisation de la base de données

def connexion():

    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row

    conn.executescript("""
        CREATE TABLE IF NOT EXISTS equipements (
            id TEXT PRIMARY KEY,
            nom TEXT NOT NULL,
            localisation TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS historique (
            id INTEGER PRIMARY KEY,
            equipment_id TEXT NOT NULL,
            date TEXT NOT NULL,
            intervention TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS tickets (
            id TEXT PRIMARY KEY,
            equipment_id TEXT NOT NULL,
            title TEXT NOT NULL,
            description TEXT NOT NULL,
            statut TEXT NOT NULL,
            utilisateur TEXT,
            approval_id TEXT UNIQUE
        );
    """)

    conn.executemany("""
        INSERT OR IGNORE INTO equipements
        VALUES (?, ?, ?)
    """, [
        ("PUMP-001", "Pompe centrifuge", "Atelier A"),
        ("MOTOR-001", "Moteur électrique", "Atelier B")
    ])

    conn.executemany("""
        INSERT OR IGNORE INTO historique
        VALUES (?, ?, ?, ?)
    """, [
        (1, "PUMP-001", "2026-11-10",
         "Inspection générale de la pompe"),

        (2, "PUMP-001", "2026-11-25",
         "Contrôle des vibrations"),

        (3, "MOTOR-001", "2026-12-01",
         "Inspection visuelle du moteur")
    ])

    conn.execute("""
        INSERT OR IGNORE INTO tickets
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (
        "TICKET-001",
        "PUMP-001",
        "Contrôle de vibrations",
        "Vérification à planifier par un technicien",
        "ouvert",
        "demo",
        None
    ))

    conn.commit()

    return conn


# Contrôle d'autorisation côté serveur

def verifier_acces(equipment_id, ecriture=False):

    utilisateur = os.getenv("MAINTIDOC_USER_ID", "")
    role = os.getenv("MAINTIDOC_ROLE", "")

    autorises = {
        x.strip()
        for x in os.getenv(
            "MAINTIDOC_EQUIPMENT_IDS", ""
        ).split(",")
        if x.strip()
    }

    if not utilisateur:
        raise PermissionError("Utilisateur non autorisé.")

    if role not in ("lecture", "technicien"):
        raise PermissionError("Rôle non autorisé.")

    if equipment_id not in autorises:
        raise PermissionError("Accès à cet équipement refusé.")

    if ecriture and role != "technicien":
        raise PermissionError("Création de ticket interdite.")

    return utilisateur


# Outil 1 : consultation de l'historique

@mcp.tool()
def get_equipment_history(equipment_id: str) -> list[dict]:
    """Consulte l'historique d'intervention d'un équipement."""

    verifier_acces(equipment_id)

    with closing(connexion()) as conn:

        lignes = conn.execute("""
            SELECT date, intervention
            FROM historique
            WHERE equipment_id = ?
            ORDER BY date DESC
        """, (equipment_id,)).fetchall()

        return [dict(ligne) for ligne in lignes]


# Outil 2 : consultation des tickets ouverts

@mcp.tool()
def get_open_tickets(equipment_id: str) -> list[dict]:
    """Consulte les tickets ouverts d'un équipement."""

    verifier_acces(equipment_id)

    with closing(connexion()) as conn:

        lignes = conn.execute("""
            SELECT id, title, description, statut
            FROM tickets
            WHERE equipment_id = ?
            AND statut = 'ouvert'
        """, (equipment_id,)).fetchall()

        return [dict(ligne) for ligne in lignes]


# Vérification cryptographique de l'approbation

def verifier_approbation(
    approval_token,
    utilisateur,
    equipment_id,
    title,
    description
):

    secret = os.getenv("MAINTIDOC_APPROVAL_SECRET", "")

    if len(secret) < 32:
        raise PermissionError("Secret d'approbation non configuré.")

    try:

        payload_b64, signature = approval_token.split(".", 1)

        signature_attendue = hmac.new(
            secret.encode(),
            payload_b64.encode(),
            hashlib.sha256
        ).hexdigest()

        if not hmac.compare_digest(
            signature,
            signature_attendue
        ):
            raise PermissionError("Signature invalide.")

        payload = json.loads(
            base64.urlsafe_b64decode(payload_b64)
        )

        if payload["exp"] < time.time():
            raise PermissionError("Approbation expirée.")

        valeurs = {
            "user_id": utilisateur,
            "equipment_id": equipment_id,
            "title": title,
            "description": description
        }

        for cle, valeur in valeurs.items():

            if payload.get(cle) != valeur:
                raise PermissionError(
                    "Le contenu approuvé ne correspond pas au ticket."
                )

        if not isinstance(payload["jti"], str) or not payload["jti"]:
            raise PermissionError("Approbation invalide.")

        return payload["jti"]

    except (ValueError, KeyError, TypeError) as e:

        raise PermissionError(
            "Jeton d'approbation invalide."
        ) from e


# Outil 3 : création contrôlée d'un ticket

@mcp.tool()
def create_ticket(
    equipment_id: str,
    title: str,
    description: str,
    approval_token: str
) -> dict:
    """Crée un ticket uniquement après approbation valide."""

    utilisateur = verifier_acces(
        equipment_id,
        ecriture=True
    )

    approval_id = verifier_approbation(
        approval_token,
        utilisateur,
        equipment_id,
        title,
        description
    )

    with closing(connexion()) as conn:

        with conn:

            conn.execute("BEGIN IMMEDIATE")

            # Prévention des doublons

            existant = conn.execute("""
                SELECT id FROM tickets

                WHERE approval_id = ?

                OR (
                    equipment_id = ?
                    AND title = ?
                    AND description = ?
                    AND statut = 'ouvert'
                )
            """, (
                approval_id,
                equipment_id,
                title,
                description
            )).fetchone()

            if existant:

                return {
                    "ticket_id": existant["id"],
                    "statut": "deja_existant"
                }

            ticket_id = "TICKET-" + uuid.uuid4().hex

            conn.execute("""
                INSERT INTO tickets
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                ticket_id,
                equipment_id,
                title,
                description,
                "ouvert",
                utilisateur,
                approval_id
            ))

            return {
                "ticket_id": ticket_id,
                "statut": "cree"
            }


if __name__ == "__main__":

    mcp.run(transport="stdio")
