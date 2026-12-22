# Validation d'intégration — 4 décembre 2026

L'application n'est pas terminée. Le serveur MCP n'est pas opérationnel.

## 1. Fonctionnalités réellement testées

| Test | Résultat | Portée |
| --- | --- | --- |
| `tests/test_parcours_integration.py` | `PARCOURS_LANGGRAPH_OK` puis `PARCOURS_HTTP_OK` | Graphe local, puis client HTTP de test |
| `tests/test_adaptateur_mcp_tickets.py` | `ADAPTATEUR_MCP_OK` | Contrats d'outils, sans SDK |
| `tests/test_protocole_mcp.py` | `MCP_CLIENT_REEL_ABSENT` | Le protocole n'a pas été exécuté |
| `tests/test_tickets_metier.py` | `TICKETS_METIER_OK` | Serveur fictif |
| `tests/test_tickets_simulation.py` | `TICKETS_SIMULATION_OK` | Serveur fictif |
| `tests/test_transport_http_demonstration.py` | `TRANSPORT_HTTP_DEMONSTRATION_OK` | Application HTTP isolée |
| `tests/test_interface_demonstration.py` | `INTERFACE_DEMONSTRATION_OK` | Harnais Streamlit, sans le processus du port 8501 |
| `tests/test_bot_demonstration.py` | `BOT_DEMONSTRATION_OK` | Bot non connecté |
| `tests/test_controles_securite.py` | `CONTROLES_SECURITE_OK` | Données fictives |
| `tests/test_api_fastapi.py` | `API_FASTAPI_OK` | API publique, service factice |
| `tests/test_integration_fictive.py` | `INTEGRATION_FICTIVE_OK` | Chaîne fictive |

Aucun de ces tests n'a lancé Qwen2.5-VL, BGE-M3, ni un modèle d'embedding.

## 2. Redémarrage Streamlit

Non effectué.

Avant la décision : 2,3 Gio libres, 3 988 pages libres sur 1 048 576, compresseur chargé, 11 224 261 sorties d'échange. Après les tests légers : 1,3 Gio libres et 3 888 pages libres.

Le processus MaintiDoc est le PID 82296, répertoire `/Users/hmid/Desktop/MaintiDoc`, commande `streamlit run app.py --server.address 127.0.0.1 --server.port 8501`, démarré le 3 décembre 2026 à 10:22:17. `app.py` a été modifié le 4 décembre à 09:55:18. La santé HTTP reste `ok`. Le processus du port 8502 est un autre tableau de bord et n'a pas été touché. Docker sur le port 8000 et PostgreSQL n'ont pas été touchés.

La page « Démonstration » n'a pas été vue dans le serveur actif. Le parcours d'écran brouillon, approbation, création et annulation reste celui du harnais, déjà observé par `INTERFACE_DEMONSTRATION_OK`.

## 3. Parcours de bout en bout

Équipement `EQ-DEMO-POMPE`, utilisateur `demo-technicien`, titre et description fixes.

Observé sur LangGraph, puis séparément sur le transport HTTP de démonstration :

1. Historique fictif renvoyé avec la bannière fictive.
2. Liste des tickets ouverts vide au départ.
3. Brouillon créé, aucun ticket encore.
4. Le brouillon renvoie le titre et la description exacts.
5. L'approbation émet un jeton serveur, toujours sans ticket.
6. La création produit un ticket ouvert.
7. Le même jeton et le même contenu renvoient le même numéro. Un seul ticket existe.
8. Une description modifiée est refusée.
9. L'annulation passe le ticket à `annule`.
10. `POMPE-REELLE` est refusé.

Tous les tickets créés portent un identifiant `EQ-DEMO-`.

## 4. LangGraph

Statut : `IMPLEMENTED_AND_TESTED` pour ce graphe local à une étape.

`construire_graphe` enchaîne les actions `historique`, `tickets`, `brouillon`, `approuver`, `creer` et `annuler` sur `ServeurSimulation`. `PARCOURS_LANGGRAPH_OK` est le parcours complet. Le graphe n'ouvre ni socket, ni PostgreSQL, ni équipement réel.

## 5. Protocole MCP

Statut : `BLOCKED_EXTERNAL_DEPENDENCY`.

`src/adaptateur_mcp_tickets.py` traduit six outils vers le serveur fictif. Les trois outils demandés sont `get_equipment_history`, `get_open_tickets` et `create_ticket`. Le brouillon, l'approbation et l'annulation sont des outils du même adaptateur, parce que la création exige un jeton émis par le serveur. L'identité vient de l'argument `user_id` de l'appelant de confiance. Un `user_id` ou un `approved` placé dans les arguments de l'outil est refusé. `pilotage_machine` est refusé.

Le transport prévu pour un essai futur est **stdio**, afin de ne pas publier de port. Il n'est pas démarré. `serveur_mcp_operationnel()` renvoie `False`. `tests/test_protocole_mcp.py` s'arrête sur `MCP_CLIENT_REEL_ABSENT` tant que le paquet `mcp` est absent. S'il était installé sans client branché, ce test échouerait au lieu de déclarer un succès.

## 6. Dépendances manquantes

Python du projet : 3.11.18. Présents et compatibles avec les bornes lues sur PyPI pour `mcp` 2.3.0 : Pydantic 2.14.4, Starlette 1.10.0, FastAPI 0.165.1, AnyIO 4.16.0, `httpx` 0.28.1 et `httpx2` 2.16.2 dans deux modules distincts, jsonschema 4.26.0, OpenTelemetry API 1.45.3, Uvicorn 0.55.0, python-multipart 0.0.34, typing-extensions 4.16.0, typing-inspection 0.4.5.

Absents : `mcp`, `mcp-types` 2.3.0, `sse-starlette`, `pyjwt`, `cryptography`. Les roues déjà mesurées font 368 664, 69 108 et 18 969 octets pour les trois premiers paquets, et 33 860 octets pour PyJWT. L'extra `crypto` de PyJWT demanderait `cryptography`, dont la roue n'a pas été téléchargée. `sse-starlette` 3.7.1 demande `starlette>=0.49.1` ; Starlette 1.10.0 satisfait cette borne numérique. Cette compatibilité n'a pas été exécutée.

L'installation n'a pas été faite.

## 7. Limites de sécurité

L'approbation reste un jeton émis par le serveur, à usage unique hors rejeu exact, lié à l'utilisateur et au texte, avec expiration. L'en-tête `X-Utilisateur-Demo` sélectionne un utilisateur de démonstration. Ce n'est pas une authentification. Les routes de mutation ne sont pas montées sur l'API publique et aucun serveur de démonstration n'écoute. Le bot n'est pas connecté.

## 8. Disque

Avant : **2,3 Gio libres**, 99 %. Après : **1,3 Gio libres**, 100 %. Aucun modèle et aucun paquet n'ont été téléchargés. Quinze fichiers `/System/Volumes/VM/swapfile*` d'1 Gio sont présents. L'horodatage de `swapfile12` est passé à 09:59:38 pendant les tests. Aucun de ces fichiers n'a été supprimé.

## 9. Index

| Table | Vecteurs |
| --- | ---: |
| `data_chunks` | 25 |
| `data_maintidoc_table_embeddings` | 24 |
| `data_maintidoc_image_embeddings` | 3 |
| `data_maintidoc_figure_text_embeddings` | 3 |
| `data_maintidoc_figure_description_embeddings` | 7 |
| `data_maintidoc_documents_texte` | 0 |

## 10. Autorisations encore nécessaires

1. Autoriser l'installation de `mcp` 2.3.0 et des paquets absents cités plus haut, puis brancher un client MCP stdio réel.
2. Autoriser le redémarrage du seul processus Streamlit MaintiDoc quand la mémoire libre n'est plus de l'ordre de 4 000 pages, afin de voir la page « Démonstration » sur le port 8501.
3. Fournir une authentification réelle avant toute exposition des mutations.
4. Confirmer les droits d'indexation des manuels candidats. Le corpus autorisé reste à zéro document.
