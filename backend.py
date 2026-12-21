
import uuid
import time

from threading import Lock
from fastapi import FastAPI, Depends, HTTPException
from pydantic import BaseModel, Field, ConfigDict
from langgraph.types import Command

from client_mcp import appeler_outil
from identites import identifier_utilisateur

from workflow_maintenance import (
    graph,
    creer_jeton_approbation
)


app = FastAPI(
    title="MaintiDoc API",
    description="Assistant intelligent de maintenance industrielle",
    version="4.0.0"
)


brouillons_attente = {}

verrou_brouillons = Lock()
verrou_workflow = Lock()


# ==================================================
# STATUT DU SERVEUR
# ==================================================

@app.get("/")
def accueil():

    return {
        "application": "MaintiDoc",
        "version": "4.0.0",
        "statut": "operationnel"
    }


@app.get("/health")
def health():

    return {
        "status": "ok",
        "service": "MaintiDoc API"
    }


# ==================================================
# IDENTIFICATION
# ==================================================

@app.get("/me")
def profil(
    identite: dict = Depends(identifier_utilisateur)
):

    return identite


def verifier_equipement(equipment_id, identite):

    if equipment_id not in identite["equipements"]:

        raise HTTPException(
            status_code=403,
            detail="Accès à cet équipement refusé."
        )


# ==================================================
# CONSULTATION MCP
# ==================================================

@app.get("/history/{equipment_id}")
async def historique(
    equipment_id: str,
    identite: dict = Depends(identifier_utilisateur)
):

    verifier_equipement(equipment_id, identite)

    try:

        resultat = await appeler_outil(
            "get_equipment_history",
            {"equipment_id": equipment_id},
            identite=identite
        )

        return {
            "equipment_id": equipment_id,
            "historique": resultat
        }

    except Exception:

        raise HTTPException(
            status_code=502,
            detail="Erreur de consultation MCP."
        )


@app.get("/tickets/{equipment_id}")
async def tickets(
    equipment_id: str,
    identite: dict = Depends(identifier_utilisateur)
):

    verifier_equipement(equipment_id, identite)

    try:

        resultat = await appeler_outil(
            "get_open_tickets",
            {"equipment_id": equipment_id},
            identite=identite
        )

        return {
            "equipment_id": equipment_id,
            "tickets": resultat
        }

    except Exception:

        raise HTTPException(
            status_code=502,
            detail="Erreur de consultation MCP."
        )


# ==================================================
# STRUCTURE DE LA DEMANDE
# ==================================================

class DemandeTicket(BaseModel):

    model_config = ConfigDict(extra="forbid")

    equipment_id: str = Field(
        min_length=1,
        max_length=50
    )

    demande: str = Field(
        min_length=1,
        max_length=1000
    )


# ==================================================
# GÉNÉRATION DU BROUILLON
# ==================================================

@app.post("/drafts")
def preparer_ticket(
    demande: DemandeTicket,
    identite: dict = Depends(identifier_utilisateur)
):

    if identite["role"] != "technicien":

        raise HTTPException(
            status_code=403,
            detail="Création de brouillon interdite."
        )

    verifier_equipement(
        demande.equipment_id,
        identite
    )

    if not demande.demande.strip():

        raise HTTPException(
            status_code=422,
            detail="Signalement vide."
        )

    draft_id = uuid.uuid4().hex

    config = {
        "configurable": {
            "thread_id": draft_id
        }
    }

    try:

        with verrou_workflow:

            resultat = graph.invoke(
                {
                    "equipment_id": demande.equipment_id,
                    "demande": demande.demande.strip(),
                    "utilisateur": identite["user_id"],
                    "identite": identite
                },
                config=config
            )

        interruption = resultat["__interrupt__"][0]

        brouillon = interruption.value["brouillon"]

    except Exception:

        raise HTTPException(
            status_code=502,
            detail="Impossible de générer le brouillon."
        )

    with verrou_brouillons:

        maintenant = time.monotonic()

        for cle in list(brouillons_attente):

            if brouillons_attente[cle]["expiration"] <= maintenant:

                del brouillons_attente[cle]

        brouillons_attente[draft_id] = {
            "utilisateur": identite["user_id"],
            "brouillon": brouillon,
            "config": config,
            "expiration": maintenant + 600
        }

    return {
        "draft_id": draft_id,
        "statut": "en_attente_validation",
        "brouillon": brouillon
    }


# ==================================================
# CONTRÔLE DU BROUILLON
# ==================================================

def recuperer_brouillon(
    draft_id,
    identite,
    approbation=False
):

    with verrou_brouillons:

        attente = brouillons_attente.get(draft_id)

        if (
            attente is None
            or attente["utilisateur"] != identite["user_id"]
        ):

            raise HTTPException(
                status_code=404,
                detail="Brouillon introuvable."
            )

        if time.monotonic() >= attente["expiration"]:

            del brouillons_attente[draft_id]

            raise HTTPException(
                status_code=410,
                detail="Brouillon expiré."
            )

        if approbation:

            if identite["role"] != "technicien":

                raise HTTPException(
                    status_code=403,
                    detail="Approbation interdite."
                )

            verifier_equipement(
                attente["brouillon"]["equipment_id"],
                identite
            )

        return brouillons_attente.pop(draft_id)


# ==================================================
# APPROBATION HUMAINE
# ==================================================

@app.post("/drafts/{draft_id}/approve")
def approuver_ticket(
    draft_id: str,
    identite: dict = Depends(identifier_utilisateur)
):

    attente = recuperer_brouillon(
        draft_id,
        identite,
        approbation=True
    )

    try:

        jeton = creer_jeton_approbation(
            attente["brouillon"],
            identite=identite
        )

        with verrou_workflow:

            resultat = graph.invoke(
                Command(resume={
                    "approval_token": jeton
                }),
                config=attente["config"]
            )

        return resultat["resultat_ticket"]

    except Exception:

        raise HTTPException(
            status_code=502,
            detail=(
                "Création non confirmée. "
                "Consultez les tickets avant de réessayer."
            )
        )


# ==================================================
# ANNULATION
# ==================================================

@app.post("/drafts/{draft_id}/cancel")
def annuler_ticket(
    draft_id: str,
    identite: dict = Depends(identifier_utilisateur)
):

    attente = recuperer_brouillon(
        draft_id,
        identite
    )

    try:

        with verrou_workflow:

            resultat = graph.invoke(
                Command(resume={"refus": True}),
                config=attente["config"]
            )

        return resultat["resultat_ticket"]

    except Exception:

        raise HTTPException(
            status_code=502,
            detail="Impossible de confirmer l'annulation."
        )

# ==================================================
# RECHERCHE DOCUMENTAIRE
# ==================================================

from service_documentaire import repondre_document


class QuestionDocumentaire(BaseModel):

    model_config = ConfigDict(extra="forbid")

    equipment_id: str = Field(
        min_length=1,
        max_length=50
    )

    question: str = Field(
        min_length=1,
        max_length=2000
    )


@app.post("/ask")
def poser_question(
    demande: QuestionDocumentaire,
    identite: dict = Depends(identifier_utilisateur)
):

    verifier_equipement(
        demande.equipment_id,
        identite
    )

    if not demande.question.strip():

        raise HTTPException(
            status_code=422,
            detail="Question vide."
        )

    try:

        return repondre_document(
            demande.equipment_id,
            demande.question.strip()
        )

    except FileNotFoundError:

        raise HTTPException(
            status_code=404,
            detail="Document technique indisponible."
        )

    except Exception as e:

        print(
            "Erreur RAG :",
            type(e).__name__,
            flush=True
        )

        raise HTTPException(
            status_code=502,
            detail="Erreur de recherche documentaire."
        )

# ==================================================
# ANALYSE DES PHOTOGRAPHIES
# ==================================================

from fastapi import UploadFile, File, Form
from starlette.concurrency import run_in_threadpool

from service_documentaire import analyser_photo_document


@app.post("/analyze")
async def analyser_photo(
    equipment_id: str = Form(...),
    question: str = Form(...),
    photo: UploadFile = File(...),
    identite: dict = Depends(identifier_utilisateur)
):

    verifier_equipement(
        equipment_id,
        identite
    )

    if not question.strip() or len(question) > 2000:

        raise HTTPException(
            status_code=422,
            detail="Question invalide."
        )

    try:

        contenu = await photo.read(
            10 * 1024 * 1024 + 1
        )

        if len(contenu) > 10 * 1024 * 1024:

            raise HTTPException(
                status_code=413,
                detail="Photographie supérieure à 10 Mo."
            )

        return await run_in_threadpool(
            analyser_photo_document,
            equipment_id,
            question,
            contenu
        )

    except HTTPException:

        raise

    except ValueError as e:

        raise HTTPException(
            status_code=422,
            detail=str(e)
        )

    except FileNotFoundError:

        raise HTTPException(
            status_code=404,
            detail="Document technique indisponible."
        )

    except Exception as e:

        print(
            "Erreur analyse multimodale :",
            type(e).__name__,
            flush=True
        )

        raise HTTPException(
            status_code=502,
            detail="Erreur d'analyse de la photographie."
        )

    finally:

        await photo.close()
