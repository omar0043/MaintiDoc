# MaintiDoc V3 — Orchestration agentique et MCP

**Rapport de l'étape 3**  
**Étudiant :** Omar ZOUITINA — EMSI Casablanca, IA G2  
**Formation :** Double diplomation IA2-MIAGE, Université Côte d'Azur  
**Projet :** IA générative multimodale et agentique  
**Date :** 19 décembre 2026

## 1. Objectif et périmètre

La troisième étape ajoute un workflow contrôlé de gestion de maintenance à l'assistant documentaire des parties 1 et 2. Le système doit consulter le service de maintenance, préparer un ticket à partir d'un signalement puis attendre une approbation humaine explicite avant toute création.

Le service est simulé localement. La V3 conserve les fonctions RAG, l'analyse des photos, le reranking et les citations précédemment développés. Le mode documentaire et le mode MCP sont accessibles depuis la même interface Streamlit, mais ne constituent pas encore un seul parcours automatisé de la photographie au ticket.

## 2. Architecture et responsabilités

| Fichier | Responsabilité |
|---|---|
| `serveur_mcp.py` | Service MCP, données fictives SQLite, contrôle des accès et création de tickets |
| `client_mcp.py` | Connexion MCP stdio, découverte et invocation des outils |
| `workflow_maintenance.py` | Graphe d'états, génération, interruption, approbation et reprise |
| `test_securite_mcp.py` | Tests d'autorisation, d'intégrité et d'idempotence |
| `app.py` | Interface Streamlit, mode documentaire et mode maintenance |
| `pyproject.toml`, `uv.lock` | Dépendances et verrouillage des versions |

Dans le mode documentaire, la recherche reste fondée sur PostgreSQL/pgvector et les composants RAG. Dans le mode maintenance, le serveur MCP utilise une base SQLite locale et fictive. La communication entre le client et le serveur MCP se fait par stdio.

## 3. Workflow LangGraph (L3.1)

```mermaid
flowchart TD
    A([START]) --> B[Consultation MCP]
    B --> C[Génération du brouillon]
    C --> D[Interruption : validation humaine]
    D --> E{Décision humaine}
    E -->|Refus| F([END : annulation])
    E -->|Approbation| G[Création via MCP]
    G --> H[Contrôle serveur : accès et jeton]
    H -->|Autorisé| I[Enregistrement idempotent]
    I --> J([END : résultat])
    H -->|Refusé| K([Erreur : aucune action autorisée])
```

Le graphe implémente les nœuds suivants :

| Nœud | Entrées / sortie |
|---|---|
| `consultation` | Identifiant de l'équipement ; récupère historique et tickets ouverts |
| `brouillon` | Signalement et contexte ; prépare le titre et la description |
| `validation` | Interrompt l'exécution avec `interrupt()` ; attend une décision explicite |
| `creation` | Utilise le contenu approuvé et le jeton d'approbation pour appeler MCP |

Le graphe utilise `StateGraph`, `InMemorySaver`, un identifiant de thread par demande et `Command(resume=...)`. L'état transporte l'équipement, la demande, l'identité de démonstration, les sources MCP, le brouillon, la décision et le résultat.

L'interruption sépare la préparation du ticket de l'action d'écriture. Un refus conduit directement à la fin du graphe, sans appel de création.

## 4. Serveur et client MCP (L3.2–L3.3)

Le serveur expose trois outils conformes aux signatures demandées dans la feuille de route :

| Outil | Paramètres | Fonction |
|---|---|---|
| `get_equipment_history` | equipment_id | Historique des interventions |
| `get_open_tickets` | equipment_id | Tickets encore ouverts |
| `create_ticket` | equipment_id, title, description, approval_token | Création contrôlée |

Les données de démonstration comprennent les équipements PUMP-001 et MOTOR-001. Le client découvre les outils puis transmet les demandes au serveur. Pour PUMP-001, la consultation a retourné une inspection générale datée du 10 novembre 2026, un contrôle des vibrations daté du 25 novembre 2026 et les tickets ouverts effectivement enregistrés.

Le stockage SQLite permet de retrouver les tickets après la fin du workflow. Il ne s'agit pas d'une connexion à un système réel de gestion de maintenance.

## 5. Génération du brouillon (L3.4)

Le générateur Qwen2.5:3b utilise une sortie structurée Pydantic. Une première version du brouillon affichait des répétitions et mélangeait l'intervention demandée avec un ticket précédent. Cette anomalie a été détectée lors de la relecture dans Streamlit.

Le correctif limite le titre et conserve le signalement original comme description, au lieu d'enregistrer une reformulation potentiellement hallucinée. Un titre générique sert de solution de secours si la génération échoue. Le titre proposé demeure soumis à la validation humaine.

Exemple effectivement affiché après correction :

- Équipement : PUMP-001.
- Titre : Fuite inhabituelle sur la pompe PUMP-001.
- Description : Signalement du technicien : Une fuite inhabituelle a été constatée sur la pompe PUMP-001. Une inspection est demandée.

## 6. Approbation et contrôle d'accès (L3.5)

L'interface affiche le contenu exact du brouillon et exige une confirmation explicite. Le jeton n'est généré que par le code applicatif après décision humaine ; sa génération n'est pas exposée comme outil au modèle.

Le jeton signé HMAC-SHA256 associe l'identité locale de l'utilisateur, l'équipement, le titre, la description, une échéance de cinq minutes et un identifiant unique d'approbation. Le serveur vérifie la signature, l'expiration, l'identité, le contenu et les droits d'écriture. Une différence entre le contenu présenté et celui transmis à la création entraîne un refus.

Le rôle de lecture ne peut pas créer un ticket. L'accès aux équipements est également filtré côté serveur. La transaction d'écriture et la vérification des doublons permettent de retourner un ticket existant plutôt que d'en créer un second lors du scénario de rejeu testé.

Le secret reste dans l'environnement local. Ce dispositif démontre le contrôle d'autorisation et d'approbation dans un environnement de confiance ; il ne constitue pas une authentification multi-utilisateur de production.

## 7. Démonstration et résultats (L3.6)

### 7.1 Tests CLI

Les commandes ont été exécutées localement :

```powershell
uv run python client_mcp.py
uv run python workflow_maintenance.py
uv run python test_securite_mcp.py
```

Le client a listé les trois outils MCP et consulté PUMP-001. Le refus d'un brouillon a produit le statut `annule`. Une approbation a produit le statut `cree`, et une consultation ultérieure a confirmé la présence du nouveau ticket.

### 7.2 Tests de sécurité observés

| Scénario | Résultat observé |
|---|---|
| Équipement hors périmètre autorisé | Accès à cet équipement refusé |
| Jeton d'approbation invalide | Jeton d'approbation invalide |
| Modification du contenu approuvé | Le contenu approuvé ne correspond pas |
| Création par le rôle de lecture | Création de ticket interdite |
| Rejeu du même scénario approuvé | Aucun doublon créé |

Le script a terminé par : « Tous les tests de sécurité sont réussis ! ». Ces résultats portent sur les cinq scénarios exécutés, non sur un audit exhaustif de sécurité.

### 7.3 Démonstration Streamlit

1. Sélection du mode Gestion de maintenance MCP.
2. Sélection de PUMP-001 et consultation de son historique et de ses tickets.
3. Saisie d'un signalement fictif de fuite.
4. Génération d'un brouillon ; bouton de création désactivé avant confirmation.
5. Vérification et approbation du brouillon corrigé.
6. Nouvelle consultation : le ticket « Fuite inhabituelle sur la pompe PUMP-001 » apparaît dans la liste des tickets ouverts.

Cette démonstration valide le parcours d'approbation et de persistance du ticket dans l'interface.

## 8. Correspondance avec les livrables du professeur

| Référence | Livrable demandé | Réalisation |
|---|---|---|
| L3.1 | Workflow LangGraph documenté | Graphe et description des états, section 3 |
| L3.2 | Serveur MCP de démonstration | serveur_mcp.py |
| L3.3 | Client MCP intégré | client_mcp.py et workflow_maintenance.py |
| L3.4 | Génération de brouillons de tickets | Nœud de génération et interface |
| L3.5 | Validation humaine et contrôles d'accès | Interruption, signature, contrôle serveur et tests |
| L3.6 | Démonstration de bout en bout | CLI et Streamlit, section 7 |

Le critère de l'étape 3 est satisfait dans les tests réalisés : consultation de l'historique, proposition d'un ticket et création après approbation explicite. La validation académique finale relève de l'enseignant.

## 9. Continuité avec la V2

| Configuration | nDCG@5 | MRR@10 |
|---|---:|---:|
| Sans reranker | 0,7227 | 0,6606 |
| Reranker initial | 0,9421 | 0,9222 |
| Reranker adapté | 0,9345 | 0,9133 |

Ces résultats proviennent de l'évaluation de la partie 2 sur 15 questions de test indépendantes ; ils ne sont pas de nouvelles mesures de la V3. Le reranker initial est conservé, car il est le plus performant sur cet échantillon. Le corpus et les annotations semi-automatiques sont décrits dans le rapport V2.

## 10. Limites et suite du projet

- Les données MCP sont fictives, stockées localement.
- L'identité et les permissions sont fournies par l'environnement de démonstration, sans gestion de comptes réels.
- Les checkpoints LangGraph sont en mémoire ; un redémarrage interrompt une approbation en attente.
- Le titre généré peut contenir une erreur ; la validation humaine demeure nécessaire.
- Les tests exécutés ne couvrent pas toutes les attaques, tous les échecs réseau ni tous les scénarios concurrents.
- Aucune nouvelle mesure de latence, de qualité documentaire ou de ressources n'a été réalisée pour cette étape.
- La partie 4 doit encore intégrer un bot Telegram ou Discord relié à FastAPI, les identités applicatives, Docker Compose, les tests étendus et l'évaluation d'environ 150 scénarios, conformément à la feuille de route.

## Références du projet

- Feuille de route du projet IA Générative Multi Modale et Agentique — étape 3 et livrables L3.1 à L3.6.
- RAPPORT_MaintiDoc_V2.md — résultats de la partie 2.
- Code source et sorties des tests locaux de MaintiDoc V3.

## Conclusion

MaintiDoc V3 complète le RAG multimodal par un workflow agentique contrôlé. Les essais locaux démontrent la consultation MCP, l'interruption LangGraph, l'approbation humaine, l'enregistrement persistant et les contrôles de sécurité testés. La version constitue un prototype de démonstration préparant l'intégration et le déploiement de la partie 4.
