# MaintiDoc V2

Assistant documentaire multimodal destiné aux techniciens de maintenance.

**Étudiant :** Omar ZOUITINA  
**École :** EMSI Casablanca — IA G2

## Fonctionnalités

### Partie 1 — RAG documentaire

- Extraction des textes, images et tableaux.
- Indexation vectorielle avec PostgreSQL et pgvector.
- Recherche multimodale avec CLIP.
- Agent RAG avec LangChain.
- Interface Streamlit.

### Partie 2 — IA multimodale et fine-tuning

- Analyse des photographies avec Qwen2.5-VL.
- Fusion des sources documentaires.
- Reranking avec CrossEncoder.
- Dataset de 861 exemples contrôlés de manière semi-automatique.
- Fine-tuning du reranker.
- Évaluation sur 15 questions de test indépendantes.
- Réponses structurées avec Pydantic.
- Gestion des citations et des incertitudes.

## Résultats

| Configuration | nDCG@5 | MRR@10 |
|---|---|---|
| Sans reranker | 0.7227 | 0.6606 |
| Reranker initial | 0.9421 | 0.9222 |
| Reranker adapté | 0.9345 | 0.9133 |

Le reranker initial reste le plus performant sur notre jeu de test.

## Technologies

Python, LangChain, LlamaIndex, PostgreSQL, pgvector,
CLIP, Ollama, Qwen, PyTorch, Pydantic et Streamlit.

## Lancement

Démarrer Docker Desktop et Ollama, puis :

```bash
docker start maintidoc-postgres
uv run streamlit run app.py
```

## Fine-tuning et évaluation

```bash
uv run python fine_tuning.py
uv run python evaluation.py
```

Ces scripts nécessitent les datasets locaux préparés pour le projet.

## Limites

Les annotations sont en partie automatiques.
Le modèle visuel peut produire des identifications incorrectes.
MaintiDoc est un prototype d'aide documentaire et ne remplace
pas un technicien habilité.

## Rapport

Voir [le rapport comparatif V2](RAPPORT_MaintiDoc_V2.md).

Les données documentaires et les poids du modèle adapté
sont conservés localement.