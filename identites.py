
import os
import json
import hmac

from fastapi import Depends, Header, HTTPException
from fastapi.security import APIKeyHeader


cle_api = APIKeyHeader(
    name="X-Bot-Key",
    auto_error=False
)


def identifier_utilisateur(
    api_key: str = Depends(cle_api),
    telegram_id: str = Header(
        default=None,
        alias="X-Telegram-User-Id"
    )
):

    secret = os.getenv("MAINTIDOC_BOT_API_KEY", "")

    if len(secret) < 32:

        raise HTTPException(
            status_code=503,
            detail="Authentification non configurée."
        )

    if not api_key or not hmac.compare_digest(
        api_key.encode(),
        secret.encode()
    ):

        raise HTTPException(
            status_code=401,
            detail="Clé API invalide."
        )

    if not telegram_id or not telegram_id.isascii() or not telegram_id.isdigit():

        raise HTTPException(
            status_code=401,
            detail="Identité manquante ou invalide."
        )

    try:

        utilisateurs = json.loads(
            os.getenv("MAINTIDOC_TELEGRAM_USERS", "{}")
        )

        if not isinstance(utilisateurs, dict):
            raise ValueError("Configuration invalide.")

    except (ValueError, TypeError):

        raise HTTPException(
            status_code=503,
            detail="Configuration des utilisateurs invalide."
        )

    utilisateur = utilisateurs.get(telegram_id)

    if not isinstance(utilisateur, dict):

        raise HTTPException(
            status_code=403,
            detail="Utilisateur non autorisé."
        )

    role = utilisateur.get("role")
    equipements = utilisateur.get("equipements")

    if (
        role not in ["lecture", "technicien"]
        or not isinstance(equipements, list)
        or not all(isinstance(e, str) for e in equipements)
    ):

        raise HTTPException(
            status_code=403,
            detail="Permissions invalides."
        )

    return {
        "user_id": f"telegram:{telegram_id}",
        "role": role,
        "equipements": equipements
    }
