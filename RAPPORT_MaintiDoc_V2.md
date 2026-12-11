# MaintiDoc V2 — Rapport comparatif

**Étudiant :** Omar ZOUITINA — EMSI Casablanca, IA G2  
**Objet :** Étape 2 — IA multimodale et adaptation du reranker  
**Date de l'expérimentation :** 11 décembre 2026

## 1. Objectif

Étendre l'assistant documentaire de maintenance aux photographies et mesurer l'apport du reclassement des passages, avant et après adaptation. MaintiDoc est un prototype d'aide documentaire, non un dispositif de diagnostic ni de pilotage d'équipement.

## 2. Architecture et réalisations

- Extraction des textes, tableaux et figures avec PyMuPDF et LlamaIndex.
- Indexation vectorielle dans PostgreSQL avec pgvector.
- Analyse visuelle via Qwen2.5-VL (3B) ; recherche texte-image avec CLIP.
- Fusion des résultats textuels, tabulaires et visuels ; reclassement par CrossEncoder.
- Agent LangChain et génération locale avec Qwen2.5 (3B).
- Réponses structurées Pydantic : statut, réponse, citations, incertitudes et demande de clarification.
- Interface Streamlit V2 : import de PDF et d'une photographie, observations visuelles séparées de la réponse documentaire.

## 3. Préparation des données

Le corpus initial contient 35 documents, 373 pages et 1 197 passages uniques. Le jeu candidat d'adaptation comprend 861 couples question-passage (108 questions, 116 positifs, 745 négatifs, 32 documents sources). Parmi ces couples, 204 résultent d'une relecture sémantique ou d'un contrôle Qwen conservé ; 657 ont été contrôlés par des règles automatiques de concordance ou de séparation thématique. Le volume demandé est atteint, mais il ne s'agit pas d'une validation humaine exhaustive.

Un jeu indépendant a été constitué pour limiter le recouvrement exact de questions et de passages avec l'entraînement : 100 couples de validation (10 questions) et 225 couples de test (15 questions, 15 candidats par question). Les annotations du jeu indépendant sont issues d'une relecture assistée par IA, sans confirmation humaine complète. Les droits documentaires restent à vérifier avant diffusion.

## 4. Fine-tuning

| Paramètre | Valeur |
|---|---|
| Modèle initial | cross-encoder/mmarco-mMiniLMv2-L12-H384-v1 |
| Exemples d'entraînement | 861 |
| Époque | 1 |
| Taille de lot | 8 |
| Longueur maximale | 320 tokens |
| Optimiseur | AdamW, taux d'apprentissage 2 × 10⁻⁵ |
| Adaptation | Dernier bloc Transformer et tête de classification, autres paramètres du modèle de base gelés |
| Fonction de perte | BCEWithLogitsLoss pondérée |
| Exécution | CPU |
| Durée observée | 7 min 25 s |
| Perte moyenne d'entraînement | 0,391788 |
| Répertoire du modèle adapté | models/reranker_maintidoc/ |

## 5. Résultats expérimentaux

Les trois configurations sont comparées sur le même ensemble fermé de 15 questions et 225 couples annotés. Le classement sans reranker est calculé par similarité cosinus des embeddings. Les deux rerankers classent les mêmes passages candidats.

| Configuration | nDCG@5 | MRR@10 |
|---|---:|---:|
| Sans reranker | 0,7227 | 0,6606 |
| Reranker initial | **0,9421** | **0,9222** |
| Reranker adapté | 0,9345 | 0,9133 |

Le reranker initial améliore le nDCG@5 de 0,2193 et le MRR@10 de 0,2617 environ par rapport à la configuration sans reranker. Le modèle adapté dépasse également le classement sans reranker, mais reste légèrement inférieur au modèle initial (−0,0075 en nDCG@5 ; −0,0089 en MRR@10). La perte d'entraînement ne constitue pas une preuve de gain sur le test.

**Décision : conserver le reranker initial dans l'application principale et archiver le modèle adapté pour la comparaison.** La faible taille du test et le contrôle essentiellement semi-automatique des annotations limitent la portée de cette conclusion. Ces résultats évaluent le reclassement sur un ensemble de candidats, non la performance de toute la chaîne de recherche sur le corpus intégral.

## 6. Tests multimodaux observés

- **Texte :** réponse complète sur le Multi-Head Attention, avec références de pages issues du document.
- **Photographie 1 :** la pompe Warman a été incorrectement identifiée comme un engin de chantier. Cette erreur met en évidence la limite du VLM compact.
- **Photographie 2 :** une pompe industrielle et son moteur sont reconnus ; le type précis est fourni dans la question et reste incertain du point de vue visuel. La réponse documentaire cite les pages 1 et 2 du PDF de maintenance. Certaines descriptions visuelles demeurent approximatives.

- **Test documentaire final sur la photographie 2 :** la réponse a distingué les observations visuelles des opérations préventives et prédictives mentionnées dans le PDF `maintenance_pompes.pdf`, avec des références aux pages 1 et 2. Des références de page sont répétées dans l'affichage ; la terminologie et la pertinence des citations restent à contrôler. Ce test démontre le fonctionnement de la chaîne, pas l'exactitude exhaustive des recommandations.

La chaîne photo → description visuelle → recherche → fusion → réponse sourcée est fonctionnelle sur la deuxième démonstration. La reconnaissance visuelle n'est pas validée comme outil de diagnostic fiable.

Sources des photographies de démonstration : Wikimedia Commons ; *Warman centrifugal pump.jpg*, Bernard S. Janse, et *Kreiselpumpe-Elektromotor.jpg*, HopuWiki (CC BY-SA 4.0 pour cette dernière). Conserver l'attribution et vérifier les conditions de réutilisation avant diffusion.

## 7. Conclusion

L'expérimentation montre l'intérêt du reranking pour le prototype et ne démontre pas un bénéfice du fine-tuning par rapport au modèle initial. MaintiDoc V2 intègre les entrées textuelles et photographiques et génère des réponses structurées et sourcées. Les prochaines améliorations prioritaires sont la qualité des annotations, l'évaluation sur davantage de questions indépendantes et la fiabilité de la reconnaissance visuelle. Les informations insuffisantes ou ambiguës doivent conduire à une demande de clarification et non à un diagnostic certain.
