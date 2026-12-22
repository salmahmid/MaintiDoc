# Finalisation V3 — 9 décembre 2026

Le protocole MCP n'est pas opérationnel. La page « Démonstration » n'est servie par aucun processus. L'application n'est pas terminée.

## Ce qui a été fait

Aucun code nouveau. Les modules déjà validés sont toujours présents : adaptateur d'outils, serveur de tickets fictif, graphe LangGraph, page Streamlit dans `app.py`, API publique limitée à `GET /health` et `POST /ask`. Rien n'a été installé, aucun modèle n'a été téléchargé, aucun conteneur n'a été modifié, aucun fichier n'a été supprimé.

## Résultats des tests

| Test | Résultat du 9 décembre |
| --- | --- |
| `tests/test_adaptateur_mcp_tickets.py` | `ADAPTATEUR_MCP_OK` et `MCP_PROTOCOLE_NON_EXECUTE` |
| `tests/test_protocole_mcp.py` | `MCP_CLIENT_REEL_ABSENT` |
| `tests/test_tickets_metier.py` | non terminé |

Le test métier est resté bloqué dans `read` sur `.venv/.../pydantic/_migration.pyc`, avec environ 9 Mo résidents et aucun temps CPU utile. Le processus a été arrêté après plus d'une minute. Les tests suivants de la même commande n'ont pas été lancés : simulation LangGraph, bot, transport HTTP, FastAPI, harnais Streamlit. Leur dernier succès date du 4 décembre, documenté dans `docs/RAPPORT_VALIDATION_INTEGRATION_V3.md`.

## Protocole MCP

Statut : `BLOCKED_EXTERNAL_DEPENDENCY`.

`importlib` ne trouve pas `mcp` dans Python 3.11.18. `serveur_mcp_operationnel()` reste faux. Aucune négociation de protocole, aucun client et aucun serveur stdio n'ont été exécutés.

Le disque permettrait les roues déjà chiffrées le 4 décembre (`mcp` 368 664 octets, `mcp-types` 69 108, `sse-starlette` 18 969, PyJWT 33 860, plus `cryptography` non téléchargée). L'installation n'a pas été faite : elle n'est pas autorisée explicitement, et la mémoire ne permet pas de démarrer un service de plus. Un import de Pydantic, dépendance du graphe, ne s'est pas terminé.

Les paquets déjà présents et compatibles avec les bornes lues restent Pydantic 2.14.4, Starlette 1.10.0, FastAPI 0.165.1, `httpx` 0.28.1 et `httpx2` 2.16.2 dans deux modules distincts. Il manque `mcp`, `mcp-types`, `sse-starlette`, `pyjwt` et `cryptography`.

## Page Streamlit

Statut du code : la navigation contient « Démonstration » et appelle `page_demonstration`. Fichier `app.py` daté du 5 décembre 2026 à 23:35.

Statut du processus : absent. Le PID 82296 du 3 décembre n'existe plus. Rien n'écoute sur `127.0.0.1:8501`. Aucun démarrage n'a été lancé : 3 662 pages libres au contrôle, 3 735 après l'arrêt du test bloqué, sur 1 048 576 pages de 16 Kio. Le parcours réel dans le navigateur n'a donc pas eu lieu.

## Ressources

| Mesure | Valeur |
| --- | --- |
| Disque au début | 14 Gio libres, 93 % |
| Disque après l'arrêt du test | 13 Gio libres, 93 % |
| Pages libres | 3 662, puis 3 735 |
| Sorties d'échange cumulées | 1 218 052 |

Les fichiers d'échange n'ont pas été supprimés. PostgreSQL, les modèles et les conteneurs E2S n'ont pas été touchés.

## Index

Le recomptage en lecture seule du 9 décembre a abouti : 25, 24, 3, 3 et 7. La collection `data_maintidoc_documents_texte` contient 0 vecteur. L'import du pilote a pris environ 36 secondes.

## Éléments bloqués

- Serveur et client MCP réels.
- Démarrage de Streamlit et vérification de la page dans le navigateur.
- Relecture des tests qui importent Pydantic, LangGraph ou FastAPI.
- Corpus de maintenance : toujours 0 document autorisé.

## Prochaines actions

1. Autoriser explicitement l'installation de `mcp==2.3.0`, `mcp-types==2.3.0`, `sse-starlette`, `pyjwt` avec l'extra `crypto`, et la dépendance `cryptography`.
2. Laisser la mémoire remonter au-dessus de quelques milliers de pages libres avant cette installation, avant un serveur stdio et avant Streamlit. Le démarrage de Streamlit charge le service documentaire.
3. Après ces deux conditions : lancer le client MCP contre le serveur stdio, puis démarrer uniquement `streamlit run app.py` sur `127.0.0.1:8501` et parcourir brouillon, approbation, création et annulation.
4. Les cinq index ont été relus le 9 décembre : 25, 24, 3, 3 et 7. La collection de maintenance contient 0 vecteur.
