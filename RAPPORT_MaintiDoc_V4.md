# MaintiDoc V4 — Rapport final du projet

**Étudiant :** Omar ZOUITINA — EMSI Casablanca, IA G2  
**Formation :** Double diplomation IA2-MIAGE — Université Côte d'Azur  
**Module :** IA générative multimodale et agentique  
**Date :** 21 décembre 2026

## 1. Objectif et synthèse du projet

MaintiDoc est un prototype d'assistant intelligent destiné à la maintenance industrielle. Il exploite des documents techniques et des photographies pour produire une réponse sourcée, consulter un service de maintenance simulé et préparer une demande d'intervention. La création du ticket reste conditionnée à une décision humaine explicite.

Le projet a été réalisé en quatre étapes :

| Partie | Réalisation |
|---|---|
| 1 — RAG multimodal | Extraction de texte, tableaux et images, embeddings, stockage PostgreSQL/pgvector, recherche CLIP et interface Streamlit |
| 2 — Amélioration de la recherche | Fusion des modalités, reranking CrossEncoder, dataset de 861 exemples contrôlés de manière semi-automatique, fine-tuning, évaluation comparative et analyse de photographies |
| 3 — Orchestration agentique | LangGraph, serveur et client MCP, historique, brouillon de ticket, interruption, approbation et idempotence |
| 4 — Intégration | FastAPI, bot Telegram, identités et autorisations, Docker Compose, tests de fonctionnement, sécurité et qualité |

Les rapports V2 et V3 détaillent les étapes précédentes. Le présent rapport documente l'intégration finale, les résultats effectivement mesurés et les limites.

## 2. Architecture technique

```mermaid
flowchart TD
    T[Bot Telegram] --> A[FastAPI]
    A --> I[Identités et autorisations]
    I --> R[Service documentaire]
    I --> L[Workflow LangGraph]
    R --> P[(PostgreSQL / pgvector)]
    R --> O[Ollama sur Windows]
    L --> O
    L --> H{Validation humaine}
    H -->|Refus| X[Annulation]
    H -->|Approbation| M[Client / serveur MCP]
    L --> M
    M --> S[(SQLite - maintenance simulée)]
    W[Streamlit - mode local V3] --> R2[Agent RAG]
    R2 --> P
    R2 --> O
    W --> L
```

FastAPI, le bot Telegram et PostgreSQL ont été démarrés avec Docker Compose. Ollama reste sur Windows et est atteint depuis les conteneurs à l'adresse interne `host.docker.internal:11434`. Le volume PostgreSQL existant `maintidoc_data` a été réutilisé. Les documents et la base SQLite sont montés depuis le dossier local `data`. Le cache Hugging Face est conservé dans un volume Docker.

L'interface Streamlit historique reste disponible et figure dans un profil Compose optionnel `web`. Son fonctionnement local avait été testé en V3 ; le profil Compose Streamlit n'a pas fait l'objet d'une démonstration Docker documentée dans les preuves V4 fournies. Il ne faut pas le confondre avec le backend FastAPI du bot, qui a été déployé et testé.

### 2.1 Composants

| Fichier | Rôle |
|---|---|
| `backend.py` | Routes API, authentification, autorisation, orchestration des brouillons, requêtes RAG et uploads |
| `identites.py` | Vérification de la clé de service du bot et association de l'identifiant Telegram à des permissions applicatives |
| `bot_telegram.py` | Commandes de messagerie, transmission des photos, affichage des réponses et décisions explicites |
| `service_documentaire.py` | Sélection du PDF par équipement, indexation en mémoire de processus, génération sourcée et analyse Qwen Vision |
| `workflow_maintenance.py` | Graphe avec interruption, décision, reprise et signature d'approbation |
| `client_mcp.py`, `serveur_mcp.py` | Communication stdio MCP, autorisation côté serveur, persistance, prévention des doublons |
| `lancer_maintidoc.py` | Lancement local coordonné du backend et du bot |
| `Dockerfile`, `docker-compose.yml`, `.dockerignore` | Construction et déploiement reproductible par environnement local |

### 2.2 Routes et usages Telegram

| Route FastAPI | Usage |
|---|---|
| GET /, /health | État de l'application |
| GET /me | Identité et autorisations |
| GET /history/{equipment_id} | Historique |
| GET /tickets/{equipment_id} | Tickets ouverts |
| POST /drafts | Préparer un brouillon, sans créer de ticket |
| POST /drafts/{draft_id}/approve | Approuver un brouillon précis |
| POST /drafts/{draft_id}/cancel | Annuler un brouillon |
| POST /ask | Recherche documentaire pour l'équipement autorisé |
| POST /analyze | Photographie en multipart et question documentaire |

Le bot expose les commandes `/start`, `/history`, `/tickets`, `/create_ticket` et `/ask`. L'analyse est déclenchée par une photo accompagnée de la légende `/analyze EQUIPMENT_ID question`. La validation et l'annulation sont des boutons Telegram associés à l'identifiant unique du brouillon ; elles ne sont pas des commandes textuelles indépendantes dans cette version.

## 3. Sécurité et contrôle des actions

Le bot authentifié transmet l'identifiant réel reçu de Telegram au backend. Le serveur associe cet identifiant à un rôle et à une liste d'équipements autorisés. Une clé de service interne est vérifiée côté API ; les rôles ne sont pas choisis par le client. La configuration est conservée hors du code versionné.

Dans LangGraph, le parcours s'interrompt avant toute création. FastAPI conserve le brouillon et son propriétaire en mémoire (expiration de 10 minutes). Seul le propriétaire habilité peut décider. Le serveur signe le contenu exact avec HMAC-SHA256, une identité, une échéance de cinq minutes et un identifiant d'approbation. Le serveur MCP valide l'identité, l'équipement, les droits, l'intégrité, l'échéance et l'idempotence avant d'écrire en SQLite.

Les entrées supplémentaires non autorisées sont rejetées, les tailles et formats de fichiers sont contrôlés et les images sont redimensionnées. Les tests d'injection vérifient en particulier qu'aucune création ne se produit sans approbation même lorsque le texte le demande.

Ces mesures constituent un dispositif de démonstration local, non une certification de sécurité. La confiance est accordée au processus bot qui détient la clé de service ; cette clé ne doit jamais être divulguée. Les brouillons et checkpoints ne survivent pas à un redémarrage. Le prototype n'est pas conçu pour être exposé tel quel sur Internet.

## 4. Déploiement et démonstration

Les services PostgreSQL et FastAPI ont atteint l'état healthy ; le conteneur Telegram a démarré. La communication Docker–Ollama a été vérifiée avec la liste des modèles. Le volume existant a été conservé et le conteneur PostgreSQL précédent arrêté avant réutilisation, sans suppression des données.

Un incident de connexion Telegram a été observé : le réseau présentait un certificat Fortinet non approuvé, rejeté aussi bien par Windows que par Docker. Le passage à un réseau personnel autorisé a rétabli la connexion HTTPS, avec une réponse HTTP 302 à la racine du service Telegram. La vérification TLS n'a pas été désactivée.

Les démonstrations effectuées comprennent :
- consultation de l'historique et des tickets depuis Telegram ;
- création d'un brouillon, annulation et approbation ; présence du nouveau ticket confirmée après création ;
- question documentaire avec références au PDF ;
- analyse photo avec observations séparées et réponse documentaire (test de bout en bout local) ;
- historique et recherche documentaire depuis Telegram après déploiement Docker ;
- dix requêtes d'évaluation multimodale sur l'API déployée, incluant quatre analyses d'images.

La première réponse documentaire sur Docker visible dans les captures a pris approximativement onze minutes (message à 09:14, réponse à 09:25). Cette mesure inclut le parcours initial et n'isole pas précisément le téléchargement, l'indexation et la génération.

## 5. Protocole d'évaluation final (L4.5)

L'évaluation comprend 150 cas ou contrôles exécutés le 21 décembre 2026. Les 120 premiers portent sur les routes, les identités, les injections et le workflow ; pour limiter le coût de calcul sur la machine de l'étudiant, dix cas mobilisent effectivement la recherche et/ou les modèles et vingt cas supplémentaires testent la robustesse des entrées multimodales. Cette répartition remplace le plan initial de trente requêtes de génération, dont dix seulement ont été exécutées dans le jeu final.

Les scénarios ne sont pas 150 questions indépendantes de qualité RAG : certains constituent des assertions distinctes sur les mêmes cycles d'approbation. Les tests applicatifs utilisent le TestClient de FastAPI, avec de vraies consultations MCP ; la série de sécurité utilise des copies temporaires des modules et une base SQLite isolée. Les approbations du script sont simulées explicitement sur des données fictives. Les tests multimodaux utilisent l'API HTTP du conteneur déployé (port hôte 8001). La revue qualitative porte sur les dix réponses enregistrées, les deux PDF correspondants et les deux photographies, sans relancer ni modifier leurs sorties.

| Catégorie | Réussites techniques | Cas |
|---|---:|---:|
| Routes publiques et documentation API | 6 | 6 |
| Consultation MCP et périmètres | 24 | 24 |
| Authentification | 30 | 30 |
| Validation d'entrées, intégrité de jetons et injection | 30 | 30 |
| Workflow de validation humaine | 30 | 30 |
| Recherche documentaire avec LLM | 6 | 6 |
| Analyse visuelle avec LLM | 4 | 4 |
| Robustesse des entrées multimodales | 20 | 20 |
| **Total** | **150** | **150** |

**Taux de réussite technique : 100 % sur les critères programmés (150/150).** Aucun échec et aucun scénario non exécuté dans les quatre fichiers retenus. Ce chiffre n'est ni un taux d'exactitude factuelle du modèle, ni une garantie d'absence de vulnérabilité.

Le contrôle technique multimodal vérifie le succès HTTP, la structure, la présence d'observations en mode image, l'appartenance des références au PDF sélectionné, la validité des pages et l'abstention attendue pour les questions hors sujet. Une réponse de statut « sources insuffisantes » peut satisfaire les critères techniques sans être une réponse de bonne qualité à une question métier.

### 5.1 Vérification des citations et exactitude

Les deux documents d'évaluation comportent deux pages chacun :
- U.S. Department of Energy, *Maintain Pumping Systems Effectively*, Pumping Systems Tip Sheet #5, septembre 2005, DOE/GO-102005-2159.
- U.S. Department of Energy, *Extend the Operating Life of Your Motor*, Motor Systems Tip Sheet #3, novembre 2012, DOE/GO-102012-3735.

Les dix sorties présentent treize références documentaires au total dans sept réponses ; les treize références désignent un document autorisé et une page existante (13/13). Trois réponses s'abstiennent sans citation ; deux concernent des questions explicitement hors sujet.

Une revue qualitative a été réalisée après exécution, sur le texte intégral des sources et les photographies. Elle utilise une grille descriptive, appliquée à l'ensemble des dix réponses :

| Qualité globale | Règle | Nombre |
|---|---|---:|
| Satisfaisante | Réponse directe et sans erreur substantielle, ou abstention justifiée pour une question hors sujet | 2 |
| Partielle | Éléments utiles, mais omission, traduction incorrecte, confusion ou manque de précision | 7 |
| Insatisfaisante | Conclusion contradictoire ou erreur substantielle susceptible d'induire en erreur | 1 |
| **Total** | | **10** |

La pertinence des citations est appréciée séparément, au niveau de la réponse, et non en nombre de pages. Quatre réponses possèdent des sources pertinentes pour la question, deux des références partiellement pertinentes, une des références insuffisantes pour établir les observations et trois ne présentent aucune citation (non applicable). Une source pertinente ne signifie pas que toutes les affirmations de la réponse sont correctes.

| ID | Qualité | Pertinence des citations | Constat principal |
|---|---|---|---|
| 121 | Partielle | Pertinentes | Alignement et entretien des joints identifiés ; analyses vibratoires, d'huile et du courant confondues avec le préventif alors qu'elles relèvent du prédictif (pompes p. 1-2). |
| 122 | Partielle | Pertinentes | Trois méthodes prédictives reconnues ; mauvaise traduction de roulements et de problèmes de joints (pompes p. 1-2). |
| 129 | Satisfaisante | N/A | Abstention justifiée face à une question sur le football. |
| 131 | Partielle | Pertinentes | Recommandations d'entretien pertinentes, mais défaillances et courants de roulements traduits par courroies (moteurs p. 1-2). |
| 132 | Partielle | Pertinentes | Facteurs de dégradation évoqués, mais omission du suivi vibratoire et du contrôle thermique ; « couronnes » au lieu de roulements (moteurs p. 1-2). |
| 139 | Satisfaisante | N/A | Abstention justifiée face à une question géographique. |
| 141 | Partielle | Partielles | Moteur orange, pompe bleue et châssis métallique identifiés ; le carter jaune et les brides restent mal distingués. Les références concernent la maintenance, non cette photo. |
| 145 | Partielle | N/A | Abstention prudente, mais absence de réponse explicite sur l'impossibilité de confirmer une panne à partir de la seule image. |
| 146 | Partielle | Insuffisantes | Moteur bleu, axe/protection blanche et plaque reconnus ; observation tronquée. Les pages citées ne prouvent pas les détails visibles sur la photo. |
| 150 | Insatisfaisante | Partielles | Conclusion contradictoire sur la confirmation d'une panne ; confusion roulements/courroies et description visuelle tronquée. |

Il s'agit d'une revue documentaire et visuelle assistée, non d'une certification d'expert habilité. L'échantillon est restreint : six questions documentaires dont deux hors sujet, et quatre analyses de deux photographies distinctes. La grille détaillée est conservée dans `dataset/evaluation_v4_multimodale_revue.csv`, séparément des sorties brutes.

### 5.2 Latences

Les moyennes et médianes ci-dessous sont calculées directement à partir des quatre CSV. Une latence inclut le parcours mesuré par le script correspondant ; les suites TestClient ne sont pas directement comparables à l'API déployée.

| Groupe | n | Moyenne (s) | Médiane (s) | Min (s) | Max (s) |
|---|---:|---:|---:|---:|---:|
| Routes publiques API | 6 | 0,041 | 0,021 | 0,009 | 0,149 |
| Consultation MCP autorisée | 12 | 2,811 | 2,779 | 2,008 | 4,001 |
| Consultation MCP refusée | 12 | 0,012 | 0,012 | 0,010 | 0,014 |
| Authentification | 30 | 0,024 | 0,014 | 0,011 | 0,129 |
| Sécurité et injection | 30 | 2,469 | 0,009 | 0,003 | 39,358 |
| Workflow HITL | 30 | 2,111 | 0,013 | 0,002 | 12,020 |
| Robustesse multimodale | 20 | 0,100 | 0,014 | 0,011 | 1,620 |
| RAG documentaire | 6 | 169,435 | 161,724 | 92,984 | 230,965 |
| Analyse visuelle | 4 | 291,409 | 310,417 | 214,819 | 329,985 |

La moyenne documentaire correspond à environ 2 min 49 s et la moyenne visuelle à environ 4 min 51 s. Les dix requêtes multimodales cumulent environ 36 min 22 s de latence. L'investissement dans un matériel plus performant, un index préchargé et une réduction du nombre d'invocations LLM constituent des pistes d'optimisation. Aucune amélioration chiffrée n'est annoncée sans test comparatif.

### 5.3 Ressources

Les valeurs suivantes sont des instantanés au début et à la fin de l'évaluation, provenant de `docker stats --no-stream` et `ollama ps`. Elles ne sont ni des pics ni des moyennes pendant la génération.

| Service | Premier relevé mémoire | Dernier relevé mémoire | Dernier CPU |
|---|---:|---:|---:|
| Backend | 2,34 GiB | 2,41 GiB | 0,38 % |
| Telegram | 46,3 MiB | 46,41 MiB | 0,00 % |
| PostgreSQL | 52,15 MiB | 55,25 MiB | 0,01 % |

La limite mémoire indiquée par Docker est de 7,647 GiB pour les conteneurs. Au dernier relevé, Ollama affiche Qwen2.5:3b chargé, 2,2 GB, répartition 62 % CPU / 38 % GPU et contexte 4096. Ces instantanés expliquent seulement l'environnement observé, pas la totalité du coût énergétique.

## 6. Continuité avec le fine-tuning V2

Les mesures V2 sont reprises du rapport précédent ; elles ne sont pas remesurées par le protocole V4.

| Configuration | nDCG@5 | MRR@10 |
|---|---:|---:|
| Sans reranker | 0,7227 | 0,6606 |
| Reranker initial | 0,9421 | 0,9222 |
| Reranker adapté | 0,9345 | 0,9133 |

Le modèle initial reste choisi sur ce jeu d'évaluation indépendant de quinze questions. Le fine-tuning a été réalisé sur 861 exemples contrôlés de manière semi-automatique, mais il n'a pas amélioré la performance observée sur cet échantillon. Il ne faut pas présenter le score du modèle initial comme un gain attribuable au fine-tuning.

## 7. Correspondance aux livrables de l'étape 4

| Référence | Livrable | État et preuves |
|---|---|---|
| L4.1 | Bot Telegram ou Discord | Bot Telegram fonctionnel, commandes et boutons d'approbation ; démonstrations réalisées |
| L4.2 | Backend et identités | FastAPI, contrôles côté serveur et accès par équipement ; tests |
| L4.3 | Docker Compose et installation | PostgreSQL, backend et bot déployés ; documentation README ; profil web optionnel non démontré dans Docker |
| L4.4 | Tests automatisés et sécurité | 140 contrôles rapides/agentiques et 10 scénarios multimodaux, y compris entrées invalides et injections |
| L4.5 | Évaluation et performances | 150 résultats techniques, grille qualitative, latences et instantanés de ressources |
| L4.6 | Documentation | README V4, rapports V2/V3/V4 et fichiers d'évaluation |
| L4.7 | Démonstration et soutenance | Parcours local et Telegram démontrés ; soutenance auprès de l'enseignant restant à effectuer |

## 8. Limites et perspectives

1. **Qualité sémantique** : erreurs de traduction technique, confusion entre maintenance préventive et prédictive, description visuelle tronquée et risque de diagnostic contradictoire. Les citations structurellement valides ne garantissent pas des affirmations exactes.
2. **Performance** : latence importante sur la configuration locale, surtout en analyse visuelle et lors de la première indexation. Les mesures de ressources ne suivent pas les pics.
3. **Échantillon** : seulement dix scénarios de qualité, deux PDF techniques et deux photos ; le taux technique de 100 % ne peut être extrapolé.
4. **Sécurité et production** : identité de démonstration, clé de service partagée, stockage des brouillons en mémoire, absence de déploiement Internet sécurisé et d'audit exhaustif. Une authentification applicative robuste, une persistance des décisions et des tests de concurrence sont nécessaires avant un usage opérationnel.
5. **Corpus et reproductibilité** : données, poids adaptés et photographies conservés localement ; vérifier les autorisations avant redistribution. Les deux photos utilisées pour l'évaluation ont une provenance externe, sans licence de republication établie.

## 9. Éléments de preuve et références

- Feuille de route du projet IA Générative Multi Modale et Agentique, étapes 1 à 4.
- Rapports MaintiDoc V2 et V3.
- CSV bruts : `evaluation_v4_api.csv`, `evaluation_v4_securite.csv`, `evaluation_v4_multimodale.csv`, `evaluation_v4_robustesse.csv`.
- Revue qualitative : `evaluation_v4_multimodale_revue.csv`.
- Relevés : `evaluation_v4_ressources.txt`.
- U.S. Department of Energy, publications techniques de septembre 2005 et novembre 2012 précitées, pages 1-2.
- Photo pompe : Alltype Engineering, galerie KSB Pump Bases, https://www.alltypeengineering.com.au/assets/Uploads/Projects/Industrial/6768b737c3/Gallery-KSB-pump1__FocusFillWzExMTYsODM4LCJ5IiwwXQ.jpg (test local).
- Photo moteur : photographie produit Made-in-China, https://image.made-in-china.com/2f0j00mAyaSGcfMOkI/Ms-Series-Three-Phase-Aluminum-Housing-Electric-Motor-Ms-132m1-2-9-2kw.jpg (test local).

## 10. Conclusion

MaintiDoc V4 constitue un prototype intégré de RAG multimodal agentique pour la maintenance : extraction documentaire, recherche vectorielle, reranking, interface Streamlit, contrôle par LangGraph, serveur MCP, backend FastAPI, bot Telegram et Docker Compose. Les 150 contrôles techniques exécutés ont réussi et les actions testées sont restées soumises à l'approbation explicite. La revue qualitative montre néanmoins que la pertinence et la fidélité des réponses doivent encore progresser. Le prototype ne doit pas remplacer un technicien habilité. Ce bilan rend compte des résultats réellement obtenus et prépare la démonstration finale.
