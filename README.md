# MaintiDoc V3

Assistant intelligent de maintenance industrielle : recherche documentaire multimodale et gestion agentique des interventions.

**Étudiant :** Omar ZOUITINA  
**École :** EMSI Casablanca — IA G2  
**Projet :** IA générative multimodale et agentique — double diplomation IA2-MIAGE, Université Côte d'Azur

## Fonctionnalités

### Partie 1 — RAG documentaire

- Extraction des textes, images et tableaux à partir de PDF.
- Indexation vectorielle avec PostgreSQL et pgvector.
- Recherche multimodale avec CLIP.
- Agent RAG avec LangChain et LlamaIndex.
- Interface Streamlit.

### Partie 2 — IA multimodale et fine-tuning

- Analyse des photographies avec Qwen2.5-VL.
- Fusion des sources documentaires et reranking CrossEncoder.
- Dataset de 861 exemples contrôlés de manière semi-automatique.
- Fine-tuning du reranker et évaluation sur 15 questions de test indépendantes.
- Réponses structurées avec Pydantic, citations et incertitudes.

### Partie 3 — Orchestration agentique et MCP

- Workflow LangGraph : consultation, brouillon, interruption, décision humaine et création conditionnelle.
- Serveur MCP simulant un service de maintenance, avec stockage SQLite.
- Client MCP utilisant le transport stdio.
- Consultation des historiques et des tickets ouverts.
- Génération du titre d'un ticket avec Qwen ; description fidèle au signalement original.
- Approbation ou refus explicite dans Streamlit et dans le test CLI.
- Contrôles d'accès côté serveur, signature de l'approbation et idempotence.

## Architecture

L'interface Streamlit propose deux modes :

1. **Assistant documentaire** : PDF et photographies → RAG multimodal → reranking → réponse sourcée.
2. **Gestion de maintenance MCP** : sélection de l'équipement → LangGraph → historique et tickets MCP → brouillon → validation humaine → création ou annulation.

Les deux modes partagent l'application mais restent des parcours distincts dans la V3.

## Résultats du reranking (partie 2)

| Configuration | nDCG@5 | MRR@10 |
|---|---:|---:|
| Sans reranker | 0.7227 | 0.6606 |
| Reranker initial | 0.9421 | 0.9222 |
| Reranker adapté | 0.9345 | 0.9133 |

Le reranker initial reste le plus performant sur le jeu de test utilisé.

## Résultats de la partie 3

Les tests exécutés localement ont démontré : refus d'un équipement non autorisé, refus d'un jeton invalide, refus d'un contenu différent du contenu approuvé, refus d'une création avec un rôle de lecture et prévention des doublons. Le refus puis l'approbation du workflow ont été testés en CLI. L'interface Streamlit a permis de consulter PUMP-001, préparer un ticket de fuite et vérifier sa présence parmi les tickets ouverts après approbation.

## Technologies

Python, LangChain, LlamaIndex, LangGraph, MCP, PostgreSQL, pgvector, SQLite, CLIP, Ollama, Qwen, PyTorch, Pydantic, Docker et Streamlit.

## Lancement local (Windows PowerShell)

Démarrer Docker Desktop et Ollama. Depuis le répertoire du projet :

```powershell
uv sync --link-mode copy
docker start maintidoc-postgres
```

Les paramètres PostgreSQL doivent être configurés dans le fichier local `.env` de la V2. Les modèles Ollama utilisés sont `qwen2.5:3b` et `qwen2.5vl:3b`. Les télécharger si nécessaire avec `ollama pull`.

Configurer la session de démonstration MCP dans le même terminal :

```powershell
$env:MAINTIDOC_USER_ID = "technicien-demo"
$env:MAINTIDOC_ROLE = "technicien"
$env:MAINTIDOC_EQUIPMENT_IDS = "PUMP-001,MOTOR-001"
$env:MAINTIDOC_APPROVAL_SECRET = (uv run python -c "import secrets; print(secrets.token_hex(32))").Trim()

uv run streamlit run app.py
```

Le secret généré doit rester local et ne doit jamais être publié sur GitHub. Les identités et rôles sont des paramètres de démonstration définis dans l'environnement de confiance, et non une authentification de production.

## Tests MCP et LangGraph

Dans le même terminal configuré :

```powershell
uv run python client_mcp.py
uv run python workflow_maintenance.py
uv run python test_securite_mcp.py
```

Les deux derniers scripts proposent une confirmation interactive. Les tests créent uniquement des tickets fictifs dans la base de démonstration locale si l'utilisateur les approuve.

## Fine-tuning et évaluation

```powershell
uv run python fine_tuning.py
uv run python evaluation.py
```

Ces scripts nécessitent les datasets locaux préparés pour le projet. Les données documentaires, les fichiers intermédiaires, la base SQLite de démonstration et les poids du modèle adapté sont conservés localement.

## Limites

- Les annotations du dataset sont en partie automatiques.
- Le modèle visuel et le générateur de titre peuvent produire des erreurs.
- Le workflow utilise une mémoire de checkpoint en processus : les approbations en attente ne survivent pas à un redémarrage.
- L'autorisation MCP repose sur une identité locale de démonstration. L'authentification des utilisateurs réels, le déploiement intégré et l'évaluation élargie relèvent de la partie 4.
- MaintiDoc est un prototype d'assistance et ne remplace pas un technicien habilité.

## Documentation

- [Rapport comparatif V2](RAPPORT_MaintiDoc_V2.md)
- [Rapport V3 — orchestration agentique et MCP](RAPPORT_MaintiDoc_V3.md)
