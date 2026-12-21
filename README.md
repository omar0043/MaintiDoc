# MaintiDoc V4

Assistant intelligent de maintenance industrielle : RAG multimodal, orchestration agentique contrôlée, API FastAPI et bot Telegram.

**Étudiant :** Omar ZOUITINA — EMSI Casablanca, IA G2  
**Formation :** Double diplomation IA2-MIAGE — Université Côte d'Azur

## Fonctionnalités

| Partie | Réalisations |
|---|---|
| 1 | PDF, extraction texte/images/tableaux, embeddings, PostgreSQL/pgvector, recherche CLIP, Streamlit |
| 2 | Fusion multimodale, CrossEncoder, fine-tuning sur 861 exemples contrôlés de manière semi-automatique, citations structurées, analyse de photos |
| 3 | LangGraph, MCP stdio, SQLite, historique et tickets, génération de brouillons, validation humaine, contrôle des accès et idempotence |
| 4 | FastAPI, identités applicatives, Telegram, analyses documentaires et visuelles, Docker Compose, évaluation de 150 cas techniques |

## Architecture

- **Streamlit** : mode local documentaire et maintenance de la V3, profil Compose optionnel.
- **Telegram** : interface mobile connectée à FastAPI.
- **FastAPI** : validation des entrées, identification de l'utilisateur, accès aux équipements et orchestration.
- **RAG** : LangChain, LlamaIndex, CLIP, reranking, Qwen via Ollama ; stockage PostgreSQL/pgvector.
- **Maintenance** : LangGraph et MCP stdio ; tickets fictifs stockés en SQLite.
- **Déploiement** : Docker Compose pour PostgreSQL, backend et Telegram ; Ollama demeure sur la machine Windows.

## Résultats

### Partie 2 — Recherche documentaire

| Configuration | nDCG@5 | MRR@10 |
|---|---:|---:|
| Sans reranker | 0.7227 | 0.6606 |
| Reranker initial | 0.9421 | 0.9222 |
| Reranker adapté | 0.9345 | 0.9133 |

Le reranker initial reste le plus performant sur le jeu de test utilisé.

### Partie 4 — Évaluation finale

150/150 cas techniques ont satisfait les critères programmés : 60 API/identités, 60 sécurité/workflow, 10 RAG multimodal et 20 robustesse des entrées. La revue qualitative des dix réponses a identifié 2 réponses satisfaisantes (abstentions hors sujet), 7 partielles et 1 insatisfaisante. Les 13 références retournées pointent vers des pages existantes des documents autorisés ; leur validité structurelle ne garantit pas une réponse exacte.

Latence moyenne observée : 169.435 s en recherche documentaire, 291.409 s en analyse visuelle. Les résultats détaillés figurent dans le rapport V4.

## Prérequis et données locales

- Python 3.11+, uv, Docker Desktop et Docker Compose.
- Ollama sur Windows avec les modèles `qwen2.5:3b` et `qwen2.5vl:3b`.
- Compte Telegram et bot créé avec BotFather.
- Les PDF de maintenance doivent être disponibles localement sous `data/maintenance/pompes/maintenance_pompes.pdf` et `data/maintenance/moteurs/maintenance_moteurs.pdf`.
- Les fichiers de référence et données extraites de la V1, les datasets de fine-tuning, les poids adaptés et les photos de test sont conservés localement ; ils ne sont pas redistribués dans le dépôt.
- Le volume PostgreSQL `maintidoc_data` est externe. Sur une nouvelle installation uniquement, le créer avec `docker volume create maintidoc_data`. Si un volume existe déjà, ne pas le supprimer. Les données de la V1 doivent être indexées selon les scripts correspondants.

Créer/configurer le fichier local `.env` (ne jamais le publier), en cohérence avec la base PostgreSQL :

```dotenv
DB_HOST=127.0.0.1
DB_PORT=5433
DB_NAME=<nom_de_la_base>
DB_USER=<utilisateur_de_la_base>
DB_PASSWORD=<mot_de_passe>
```

Les valeurs entre chevrons sont à remplacer localement. Dans Compose, le backend utilise le service interne `postgres:5432`, et les variables de connexion proviennent de ce fichier.

## Configuration du bot (PowerShell)

Dans le terminal du projet, configurer le token de BotFather (ne pas le partager), la clé interne API, le secret de signature et le vrai identifiant Telegram autorisé.

```powershell
$env:TELEGRAM_BOT_TOKEN = [System.Net.NetworkCredential]::new("", (Read-Host "Token du bot" -AsSecureString)).Password
$env:MAINTIDOC_BOT_API_KEY = (uv run python -c "import secrets; print(secrets.token_hex(32))").Trim()
$env:MAINTIDOC_APPROVAL_SECRET = (uv run python -c "import secrets; print(secrets.token_hex(32))").Trim()
$id = Read-Host "Identifiant numerique Telegram autorise"
$env:MAINTIDOC_TELEGRAM_USERS = ConvertTo-Json -InputObject @{$id = @{role="technicien"; equipements=@("PUMP-001","MOTOR-001")}} -Depth 4 -Compress
```

Utiliser un mode de collage approprié au terminal pour la saisie masquée. Si le token a été divulgué, le révoquer et en créer un nouveau auprès de BotFather. Le rôle et les équipements sont configurés par l'administrateur, pas par les utilisateurs.

## Déploiement Docker Compose

Démarrer Docker Desktop et Ollama, puis vérifier la connexion Ollama depuis Docker. Le modèle reste sur la machine hôte.

```powershell
docker compose config --quiet
docker run --rm curlimages/curl -fsS http://host.docker.internal:11434/api/tags
docker compose build backend
```

Si le conteneur PostgreSQL historique `maintidoc-postgres` utilise déjà le volume externe, l'arrêter avant de démarrer le PostgreSQL Compose. Ne jamais démarrer deux serveurs utilisant le même volume ni effacer celui-ci.

```powershell
docker compose up -d --no-build postgres backend telegram
docker compose ps
Invoke-RestMethod http://127.0.0.1:8001/health
```

API : http://127.0.0.1:8001/docs. Bot : envoyer les commandes dans la conversation privée Telegram.

Profil web optionnel (hérite de l'interface V3, non démontré dans Docker dans le rapport V4) :

```powershell
docker compose --profile web up -d --no-build streamlit
```

Adresse : http://127.0.0.1:8501. Arrêt des services Compose :

```powershell
docker compose stop
```

Ne pas utiliser `docker compose down -v` pour nettoyer les données utiles. En cas de problème TLS sur un réseau avec inspection HTTPS, utiliser un réseau autorisé ou demander la configuration de confiance à l'administrateur. Ne pas désactiver la vérification des certificats.

## Lancement local hors Docker applicatif

Démarrer Docker Desktop, le conteneur PostgreSQL historique et Ollama, puis :

```powershell
uv sync --link-mode copy
uv run python lancer_maintidoc.py
```

Ne pas lancer en même temps le bot local et le conteneur Telegram, ni deux backends utilisant le même port. Pour la V3 Streamlit locale, configurer `MAINTIDOC_USER_ID`, `MAINTIDOC_ROLE`, `MAINTIDOC_EQUIPMENT_IDS` et le secret d'approbation, puis `uv run streamlit run app.py`.

## Guide utilisateur Telegram

| Commande | Fonction |
|---|---|
| /start | Rôle et équipements autorisés |
| /history PUMP-001 | Historique |
| /tickets PUMP-001 | Tickets ouverts |
| /ask PUMP-001 question | Réponse documentaire sourcée |
| /analyze PUMP-001 question | Légende à joindre à une photo dans le même message |
| /create_ticket PUMP-001 signalement | Brouillon, puis boutons Approuver/Annuler |

Le bot ne crée pas un ticket sans approbation explicite du brouillon. Pour une photographie, les observations sont des hypothèses visuelles non vérifiées ; ne pas les interpréter comme un diagnostic.

## Tests et évaluation

```powershell
uv run python evaluation_v4_api.py
uv run python evaluation_v4_securite.py
uv run python evaluation_v4_robustesse.py
uv run python evaluation_v4_multimodale.py --limit 5
```

Les trois premières suites utilisent des identités fictives et le TestClient de FastAPI ; la suite de sécurité isole la base SQLite. L'évaluation multimodale se connecte à l'API Docker sur le port 8001, reprend progressivement les résultats et requiert les deux PDF ainsi que deux photos sous `dataset/photos_test/pompe.jpg` et `dataset/photos_test/moteur.jpg`. La sélection finale comprend les IDs 121, 122, 129, 131, 132, 139, 141, 145, 146 et 150. Les photos externes ne doivent pas être publiées sans vérifier les droits.

Les scripts historiques restent disponibles :

```powershell
uv run python fine_tuning.py
uv run python evaluation.py
uv run python client_mcp.py
uv run python workflow_maintenance.py
uv run python test_securite_mcp.py
```

## Documentation et limites

- [Rapport V2](RAPPORT_MaintiDoc_V2.md)
- [Rapport V3](RAPPORT_MaintiDoc_V3.md)
- [Rapport final V4](RAPPORT_MaintiDoc_V4.md)
- Résultats d'évaluation : dossier `dataset/`.

Prototype académique : permissions de démonstration, checkpoints et brouillons en mémoire, erreurs possibles du modèle, latences importantes sur une machine locale. La validation humaine, le contrôle des références et les tests réalisés ne garantissent pas un diagnostic exact. Une revue par un technicien habilité demeure indispensable. Aucune exposition publique de l'API n'est recommandée avec cette configuration.
