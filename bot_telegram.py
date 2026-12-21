from telegram.ext import MessageHandler
from email.mime import application
import os
import httpx

from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup
)

from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters
)


API_URL = os.getenv(
    "MAINTIDOC_API_URL",
    "http://127.0.0.1:8000"
).rstrip("/")


# Communication avec FastAPI

async def appeler_api(
    update,
    methode,
    route,
    donnees=None
):

    entetes = {
        "X-Bot-Key": os.environ["MAINTIDOC_BOT_API_KEY"],
        "X-Telegram-User-Id": str(
            update.effective_user.id
        )
    }

    async with httpx.AsyncClient(
    timeout=httpx.Timeout(1200.0, connect=10.0)
    ) as client:

        reponse = await client.request(
            methode,
            API_URL + route,
            headers=entetes,
            json=donnees
        )

    resultat = reponse.json()

    if reponse.status_code >= 400:

        raise ValueError(
            resultat.get(
                "detail",
                "Action refusée."
            )
        )

    return resultat



async def afficher_erreur(update, erreur):

    type_erreur = type(erreur).__name__
    module = type(erreur).__module__

    print(
        f"Erreur : {module}.{type_erreur}",
        flush=True
    )

    if isinstance(erreur, ValueError):
        message = str(erreur)
    else:
        message = f"Erreur technique : {module}.{type_erreur}"

    await update.effective_message.reply_text(message)


# Commande /start

async def start(update, context):

    try:

        identite = await appeler_api(
            update,
            "GET",
            "/me"
        )

        equipements = ", ".join(
            identite["equipements"]
        )

        await update.message.reply_text(
            "Bienvenue dans MaintiDoc V4 !\n\n"
            f"Rôle : {identite['role']}\n"
            f"Équipements : {equipements}\n\n"
            "Commandes disponibles :\n"
            "/history PUMP-001\n"
            "/tickets PUMP-001\n"
            "/create_ticket PUMP-001 votre signalement"
        )

    except Exception as e:

        await afficher_erreur(update, e)


# Commande /history

async def history(update, context):

    if len(context.args) != 1:

        await update.message.reply_text(
            "Utilisation : /history PUMP-001"
        )

        return

    equipment_id = context.args[0].upper()

    try:

        resultat = await appeler_api(
            update,
            "GET",
            f"/history/{equipment_id}"
        )

        message = f"📋 Historique de {equipment_id}\n\n"

        for intervention in resultat["historique"]:

            message += (
                f"• {intervention['date']} : "
                f"{intervention['intervention']}\n"
            )

        if not resultat["historique"]:

            message += "Aucune intervention enregistrée."

        await update.message.reply_text(message)

    except Exception as e:

        await afficher_erreur(update, e)


# Commande /tickets

async def tickets(update, context):

    if len(context.args) != 1:

        await update.message.reply_text(
            "Utilisation : /tickets PUMP-001"
        )

        return

    equipment_id = context.args[0].upper()

    try:

        resultat = await appeler_api(
            update,
            "GET",
            f"/tickets/{equipment_id}"
        )

        message = f"🎫 Tickets ouverts : {equipment_id}\n\n"

        for ticket in resultat["tickets"]:

            message += (
                f"• {ticket['title']}\n"
                f"ID : {ticket['id']}\n"
                f"Statut : {ticket['statut']}\n\n"
            )

        if not resultat["tickets"]:

            message += "Aucun ticket ouvert."

        for i in range(0, len(message), 1800):

            await update.message.reply_text(
                message[i:i + 1800]
            )

    except Exception as e:

        await afficher_erreur(update, e)


# Commande /create_ticket

async def create_ticket(update, context):

    if len(context.args) < 2:

        await update.message.reply_text(
            "Utilisation : /create_ticket PUMP-001 "
            "Description du problème"
        )

        return

    equipment_id = context.args[0].upper()
    demande = " ".join(context.args[1:])

    await update.message.reply_text(
        "Génération du brouillon en cours..."
    )

    try:

        resultat = await appeler_api(
            update,
            "POST",
            "/drafts",
            {
                "equipment_id": equipment_id,
                "demande": demande
            }
        )

        brouillon = resultat["brouillon"]
        draft_id = resultat["draft_id"]

        clavier = InlineKeyboardMarkup([
            [
                InlineKeyboardButton(
                    "✅ Approuver",
                    callback_data=f"approve:{draft_id}"
                ),
                InlineKeyboardButton(
                    "❌ Annuler",
                    callback_data=f"cancel:{draft_id}"
                )
            ]
        ])

        await update.message.reply_text(
            "📝 BROUILLON DU TICKET\n\n"
            f"Équipement : {brouillon['equipment_id']}\n"
            f"Titre : {brouillon['title']}\n"
            f"Description : {brouillon['description']}\n\n"
            "⚠️ Validation humaine obligatoire.\n"
            "Ce ticket n'a pas encore été créé.",
            reply_markup=clavier
        )

    except Exception as e:

        await afficher_erreur(update, e)


# Validation humaine depuis Telegram

async def decision_ticket(update, context):

    requete = update.callback_query

    await requete.answer()

    if update.effective_chat.type != "private":
        return

    action, draft_id = requete.data.split(":", 1)

    try:

        resultat = await appeler_api(
            update,
            "POST",
            f"/drafts/{draft_id}/{action}"
        )

        statut = resultat.get("statut")

        if statut == "cree":

            message = (
                "✅ Ticket créé avec succès !\n\n"
                f"Identifiant : {resultat['ticket_id']}"
            )

        elif statut == "annule":

            message = "❌ Ticket annulé. Aucun ticket créé."

        elif statut == "deja_existant":

            message = (
                "Ticket déjà existant. "
                "Aucun doublon créé."
            )

        else:

            message = "Résultat non confirmé."

        await requete.message.reply_text(message)

        await requete.edit_message_reply_markup(
            reply_markup=None
        )

    except Exception as e:

        await afficher_erreur(update, e)


# Démarrage du bot

async def ask(update, context):

    if len(context.args) < 2:

        await update.message.reply_text(
            "Utilisation : /ask PUMP-001 votre question"
        )

        return

    equipment_id = context.args[0].upper()

    question = " ".join(context.args[1:])

    await update.message.reply_text(
        "📚 Recherche documentaire en cours..."
    )

    try:

        resultat = await appeler_api(
            update,
            "POST",
            "/ask",
            {
                "equipment_id": equipment_id,
                "question": question
            }
        )

        message = resultat["reponse"]

        if resultat["citations"]:

            message += "\n\n📚 Références documentaires :\n"

            for source in resultat["citations"]:

                message += (
                    f"• {source['document']} "
                    f"— Page {source['page']}\n"
                )

        if resultat["incertitudes"]:

            message += "\n⚠️ Incertitudes :\n"

            for element in resultat["incertitudes"]:

                message += f"• {element}\n"

        if resultat["demande_clarification"]:

            message += (
                "\nClarification : "
                + resultat["demande_clarification"]
            )

        for i in range(0, len(message), 1800):

            await update.message.reply_text(
                message[i:i + 1800]
            )

    except Exception as e:

        await afficher_erreur(update, e)


async def analyze_photo(update, context):

    message = update.message

    legende = message.caption or ""

    parties = legende.split(maxsplit=2)

    if (
        len(parties) < 2
        or parties[0] != "/analyze"
    ):

        await message.reply_text(
            "Ajoute cette légende à ta photographie :\n"
            "/analyze PUMP-001 Décris les composants visibles"
        )

        return

    equipment_id = parties[1].upper()

    question = (
        parties[2]
        if len(parties) == 3
        else "Décris les composants visibles."
    )

    photo = message.photo[-1]

    if photo.file_size and photo.file_size > 10 * 1024 * 1024:

        await message.reply_text("Image trop volumineuse.")
        return

    await message.reply_text(
        "📷 Analyse multimodale en cours..."
    )

    try:

        fichier = await photo.get_file()

        contenu = bytes(
            await fichier.download_as_bytearray()
        )

        if len(contenu) > 10 * 1024 * 1024:

            await message.reply_text("Image trop volumineuse.")
            return

        entetes = {
            "X-Bot-Key": os.environ["MAINTIDOC_BOT_API_KEY"],
            "X-Telegram-User-Id": str(
                update.effective_user.id
            )
        }

        async with httpx.AsyncClient(
            timeout=600
        ) as client:

            reponse = await client.post(
                API_URL + "/analyze",
                headers=entetes,
                data={
                    "equipment_id": equipment_id,
                    "question": question
                },
                files={
                    "photo": (
                        "photo.jpg",
                        contenu,
                        "image/jpeg"
                    )
                }
            )

        resultat = reponse.json()

        if reponse.status_code >= 400:

            raise ValueError(
                resultat.get(
                    "detail",
                    "Analyse impossible."
                )
            )

        documentaire = resultat["documentaire"]

        texte = (
            "📷 OBSERVATIONS VISUELLES\n\n"
            + resultat["observations"]
            + "\n\n📚 RÉPONSE DOCUMENTAIRE\n\n"
            + documentaire["reponse"]
        )

        if documentaire["citations"]:

            texte += "\n\nRéférences :\n"

            for source in documentaire["citations"]:

                texte += (
                    f"• {source['document']} "
                    f"— Page {source['page']}\n"
                )

        if documentaire["incertitudes"]:

            texte += "\n⚠️ Incertitudes :\n"

            for element in documentaire["incertitudes"]:

                texte += f"• {element}\n"

        if documentaire["demande_clarification"]:

            texte += (
                "\nClarification : "
                + documentaire["demande_clarification"]
            )

        for i in range(0, len(texte), 1800):

            await message.reply_text(
                texte[i:i + 1800]
            )

    except Exception as e:

        await afficher_erreur(update, e)


def main():

    token = os.getenv("TELEGRAM_BOT_TOKEN")

    if not token:

        raise ValueError("Token Telegram non configuré.")

    if not os.getenv("MAINTIDOC_BOT_API_KEY"):

        raise ValueError("Clé API non configurée.")

    application = Application.builder().token(token).build()

    commandes = {
        "start": start,
        "history": history,
        "tickets": tickets,
        "create_ticket": create_ticket,
        "ask": ask
    }

    for commande, fonction in commandes.items():

        application.add_handler(
            CommandHandler(
                commande,
                fonction,
                filters=filters.ChatType.PRIVATE
            )
        )

    application.add_handler(
        CallbackQueryHandler(
            decision_ticket,
            pattern=r"^(approve|cancel):[a-f0-9]{32}$"
        )
    )

    print("Bot MaintiDoc V4 démarré.", flush=True)
    application.add_handler(
        MessageHandler(
            filters.PHOTO & filters.ChatType.PRIVATE,
            analyze_photo
        )
    )
    application.run_polling()


if __name__ == "__main__":

    main()
