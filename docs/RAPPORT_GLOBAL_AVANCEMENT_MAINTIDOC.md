# Rapport global d'avancement — MaintiDoc

Date : 3 décembre 2026. La feuille de route originale du Pr. Mohamed Youssfi n'est pas dans le dépôt. Les codes L1.1 à L4.7 ci-dessous suivent les quatre étapes décrites dans la mission de finalisation. Ce ne sont pas des citations d'un PDF de cours.

Aucun commit n'a été créé. BGE-M3 n'a pas été téléchargé. Qwen2.5-VL n'a pas été appelé. Aucun conteneur E2S n'a été arrêté. Les fichiers d'échange macOS n'ont pas été touchés.

## 1. Architecture initiale

Le socle déjà en place, et conservé :

- RAG contrôlé LlamaIndex sur `attention.pdf`, avec citations et refus sans preuve.
- Cinq index PGVector : 25, 24, 3, 3 et 7.
- Streamlit sur `127.0.0.1:8501`.
- Agent LangChain expérimental, non exposé par FastAPI.
- Tableaux 1 et 3 et trois figures validés. Table 2 en `REVIEW_REQUIRED`.
- Embeddings E5-small et CLIP OpenAI. Qwen2.5:3b et Qwen2.5-VL:3b déjà installés.
- Module photo `src/analyser_photo_equipement.py`, testé sur images synthétiques, sans photographie autorisée.
- FastAPI V1, testée en unité (`API_FASTAPI_OK`) et en réel sur la complexité du self-attention (`VERIFIEE`, Tableau 1, page 6). L'API a ensuite été arrêtée à cause du disque.

`attention.pdf` reste un article scientifique. Les PDF pompe et ventilateur restent des fixtures de test, pas des manuels autorisés.

## 2. Architecture après cette exécution

```text
Questions article
  Streamlit :8501 et FastAPI V1 (arrêtée)
  -> Service.executer(mode=rag)
  -> preuves validées, puis E5 / PGVector historique

Corpus de maintenance, non alimenté
  registre_corpus.py : fiche et décision d'indexation
  extraction_pages.py : couche texte PyMuPDF, OCR bloqué
  magasin_embeddings.py : interfaces BGE-M3 / Qdrant, double mémoire
  fusion_preuve.py : passages validés seulement
  reranking.py : trois configurations, scores seulement si jugements fournis
  jeu_exemples.py : format et séparation, effectif insuffisant

Démonstration fictive
  tickets_simulation.py + LangGraph
  identifiants EQ-DEMO- uniquement

Bot
  docs/ARCHITECTURE_CLIENT_BOT.md
  deploy/docker-compose.demo.yml non lancé
```

Les nouveaux modules n'ouvrent pas PostgreSQL et n'écrivent pas dans les index historiques.

## 3. Fonctionnalités réalisées et testées

| Élément | Preuve | Nature du test |
| --- | --- | --- |
| Registre et refus d'indexation sans autorisation | `REGISTRE_CORPUS_OK` | Test unitaire, fichier synthétique temporaire |
| Détection de page sans texte, OCR bloqué | `EXTRACTION_PAGES_OK` | PDF synthétiques temporaires. Tesseract absent |
| Interfaces BGE-M3 et Qdrant, non opérationnelles | `MAGASIN_EMBEDDINGS_OK` | Double mémoire. Aucun modèle |
| Fusion qui écarte une photo non validée | `FUSION_PREUVE_OK` | Passages fictifs |
| Reranking et nDCG@5 / MRR@10 | `RERANKING_OK` | Jugements synthétiques. nDCG parfait = 1,0. Ordre inverse < 1. MRR au rang 2 = 0,5. Sans jugement : aucune valeur |
| Format des exemples et séparation par document | `JEU_EXEMPLES_OK` | Deux exemples. `pret_entrainement` est faux |
| Tickets fictifs, jeton, doublon, annulation, LangGraph | `TICKETS_SIMULATION_OK` | Données `EQ-DEMO-` |
| FastAPI V1 | `API_FASTAPI_OK`, et essai réel déjà rapporté | Unité avec service factice. L'essai réel n'a pas été rejoué |

Un défaut a été corrigé : un vérificateur composé d'espaces passait le contrôle. Le validateur refuse maintenant ce champ.

## 4. Tableau L1.1 à L4.7

| Code | Exigence | Statut | Preuve |
| --- | --- | --- | --- |
| L1.1 | 30 à 50 documents autorisés, deux familles | `BLOCKED_EXTERNAL_DEPENDENCY` | Aucun manuel dans `data/`. Aucune fiche réelle créée |
| L1.2 | Registre, métadonnées, empreinte, autorisation | `PARTIAL` | Schéma testé. Zéro document autorisé enregistré |
| L1.3 | Extraction PyMuPDF | `PARTIAL` | Lecture de l'article déjà en place. Nouveau contrôle de couche texte testé sur PDF synthétiques |
| L1.4 | OCR local | `BLOCKED_EXTERNAL_DEPENDENCY` | `tesseract` absent. Statut observé `BLOQUE_MOTEUR_ABSENT`. Aucun téléchargement |
| L1.5 | BGE-M3 | `BLOCKED_EXTERNAL_DEPENDENCY` | Interface et double testés. Paquet et poids absents. Disque 4,8 Gio < 8 Gio |
| L1.6 | Qdrant séparé de PGVector | `BLOCKED_EXTERNAL_DEPENDENCY` | `qdrant_client` absent. Le double mémoire ne parle pas à PostgreSQL |
| L1.7 | RAG LangChain, FastAPI, Streamlit | `PARTIAL` | FastAPI et Streamlit testés pour l'article. Le RAG fiable reste LlamaIndex. L'agent est expérimental et masqué par l'API |
| L2.1 | VLM photo structuré | `IMPLEMENTED_AND_TESTED` | `tests/test_analyse_photo.py` déjà `ANALYSE_PHOTO_OK`. Tests techniques, client simulé |
| L2.2 | Test VLM sur photo d'équipement autorisée | `BLOCKED_EXTERNAL_DEPENDENCY` | `data/partie_2/photos/` sans photographie. Aucun appel réel dans cette exécution |
| L2.3 | RAG question + photo + preuves | `PARTIAL` | `fusion_preuve.py` testé. Pas branché au service ni au VLM |
| L2.4 | Trois configurations de reranking | `PARTIAL` | Interfaces testées sans poids. Le reranker adapté refuse de démarrer sans scoreur |
| L2.5 | nDCG@5 et MRR@10 sur un jeu réel | `NOT_STARTED` | Formules testées sur trois identifiants synthétiques. Aucun score de maintenance |
| L2.6 | Format de 800 à 1 500 exemples vérifiés | `PARTIAL` | Schéma et séparation testés. Effectif observé dans le test : 2. Seuil : 800 |
| L2.7 | Fine-tuning exécuté | `NOT_STARTED` | Aucune donnée vérifiée, disque insuffisant |
| L3.1 | Historique d'équipement fictif | `IMPLEMENTED_AND_TESTED` | `TICKETS_SIMULATION_OK`. Refus hors `EQ-DEMO-` |
| L3.2 | Tickets ouverts fictifs | `IMPLEMENTED_AND_TESTED` | Même test |
| L3.3 | Brouillon et jeton lié à l'utilisateur et au texte | `IMPLEMENTED_AND_TESTED` | Jeton incorrect refusé |
| L3.4 | Création seulement après jeton valide | `IMPLEMENTED_AND_TESTED` | Création observée uniquement avec le bon jeton |
| L3.5 | Annulation, journal, anti-doublon | `IMPLEMENTED_AND_TESTED` | Doublon refusé, annulation observée, journal contenant ces actions |
| L3.6 | Serveur MCP réseau | `BLOCKED_EXTERNAL_DEPENDENCY` | Adaptateur isolé testé. Paquet `mcp` absent. `MCP_CLIENT_REEL_ABSENT` |
| L3.7 | Graphe LangGraph de démonstration | `IMPLEMENTED_AND_TESTED` | Historique, tickets, brouillon, approbation, création, annulation. `pilotage_machine` refusé |
| L4.1 | Architecture bot Telegram ou Discord | `PARTIAL` | Document d'architecture. Aucun bot lancé, aucun jeton |
| L4.2 | Identification et droits | `PARTIAL` | Droits testés dans le serveur fictif. Pas de comptes réels |
| L4.3 | Injections de prompt | `PARTIAL` | `BOT_DEMONSTRATION_OK` refuse un message `approved=true`. Aucun bot connecté |
| L4.4 | Validation des fichiers du bot | `PARTIAL` | Le module photo teste déjà PNG, JPEG et refus. Le bot valide la forme du texte, pas les pièces jointes |
| L4.5 | Limitation des appels | `PARTIAL` | Limiteur testé en mémoire. Aucun service d'écoute |
| L4.6 | Tests d'intégration du bot | `NOT_STARTED` | Pas de jeton autorisé |
| L4.7 | Docker Compose isolé et démarré | `PARTIAL` | Fichier écrit, profil `ne-pas-demarrer`. Non lancé. E2S non inclus |

## 5. Disque et mémoire

Avant suppression du cache LAION : 4,3 Gio libres. Après : **4,8 Gio libres**, 177 Gio utilisés, 98 %. Le seuil de 8 Gio n'est pas atteint.

Suppression autorisée et faite :

- répertoire `models--laion--CLIP-ViT-B-32-laion2B-s34B-b79K` ;
- blob exclusif `hub/blobs/48/48d10e816e23264c0ea54c7dbe3a71f040a6e234eb20dec42cc8b3a19f5558d5`, 605 143 316 octets.

Aucun autre modèle du cache ne pointait vers ce blob. Aucun processus ne l'avait ouvert. Le code charge `openai/clip-vit-base-patch32`, pas LAION. Les caches pip et `llama_index` n'ont pas été supprimés.

Mémoire après les tests légers : 5 899 pages libres, compresseur 330 784 pages, échanges cumulés encore élevés. Streamlit reste le seul processus applicatif MaintiDoc actif.

Fichiers de plus de 200 Mo repérés par chemin et taille, sans lecture de leur contenu. La taille de `Docker.raw` est la taille logique, environ 228 Gio, d'un fichier creux dont l'espace alloué mesuré plus tôt dans la journée était d'environ 24 Gio.

| Octets logiques | Chemin |
| ---: | --- |
| 245 106 737 152 | `~/Library/Containers/com.docker.docker/Data/vms/0/data/Docker.raw` |
| 10 737 418 240 | `~/Library/Application Support/Claude/vm_bundles/claudevm.bundle/rootfs.img` |
| 3 200 614 720 | blob Ollama de `qwen2.5vl:3b` |
| 2 932 801 536 | image Android `E2S_Android_35`, hors du dépôt |
| 2 658 774 662 | instantané de cet émulateur |
| 2 308 964 352 et 2 203 058 176 | images système Android |
| 1 929 903 008 | blob Ollama de `qwen2.5:3b` |
| 1 730 146 304 | base d'état Cursor |
| 470 641 600 | `~/Library/Caches/llama_index/blobs/...` |
| 349 536 256 | `~/Downloads/Non confirmé 559174.crdownload` |

Ces chemins hors MaintiDoc n'ont pas été modifiés.

## 6. Index et services

| Table | Vecteurs |
| --- | ---: |
| `data_chunks` | 25 |
| `data_maintidoc_table_embeddings` | 24 |
| `data_maintidoc_image_embeddings` | 3 |
| `data_maintidoc_figure_text_embeddings` | 3 |
| `data_maintidoc_figure_description_embeddings` | 7 |

- PostgreSQL MaintiDoc : sain, actif depuis 7 jours.
- Streamlit : `ok` sur le port 8501.
- FastAPI : arrêtée. Docker écoute toujours sur toutes les interfaces du port 8000 pour E2S. Aucun Python MaintiDoc n'y écoute.
- Les cinq index n'ont pas été réécrits.

## 7. Écarts, données manquantes, sécurité

Il manque la feuille de route originale, 30 à 50 documents avec licence et droit d'indexation, une photographie d'équipement autorisée, 800 exemples vérifiés, les poids BGE-M3, Qdrant, Tesseract, le paquet MCP, et un jeton de bot fourni hors du dépôt.

Les réponses sans passage validé sont refusées par la fusion (`INSUFFICIENT_EVIDENCE`) et, dans l'API déjà essayée, par le RAG de l'article. Les analyses photo restent `PENDING_HUMAN_VALIDATION`. Le workflow de tickets refuse un équipement qui n'est pas préfixé `EQ-DEMO-`, un lecteur qui crée, un mauvais jeton et un doublon. Aucun secret n'a été ajouté au dépôt.

## 8. Fichiers

Créés : `src/registre_corpus.py`, `src/extraction_pages.py`, `src/magasin_embeddings.py`, `src/fusion_preuve.py`, `src/reranking.py`, `src/jeu_exemples.py`, `src/tickets_simulation.py`, leurs tests, `docs/ARCHITECTURE_CLIENT_BOT.md`, `deploy/docker-compose.demo.yml`, ce rapport.

Modifiés : `src/api_maintidoc.py` (descriptions OpenAPI), `tests/test_api_fastapi.py` (contrôle du schéma).

Supprimés hors dépôt : le répertoire et le blob LAION exclusif cités plus haut.

## 9. Actions qui demandent une intervention

1. Fournir la feuille de route originale si elle diffère de cette mission.
2. Fournir les documents de maintenance et leur autorisation écrite. Sans cela, L1.1 reste bloqué.
3. Libérer le disque jusqu'à 8 Gio avant BGE-M3, Qdrant ou un moteur OCR. Le cache `llama_index` de 471 Mo et le téléchargement incomplet de 350 Mo peuvent être examinés, mais ils n'ont pas été effacés.
4. Déposer une photographie non confidentielle autorisée avant tout appel VLM.
5. Installer le paquet `mcp` seulement après accord, si un serveur MCP réseau est exigé.
6. Fournir un jeton de bot hors du dépôt avant L4.6. Ne pas lancer `deploy/docker-compose.demo.yml` sur ce disque.

## 10. Continuation — préparation du corpus et contrôles

Même jour, après le rapport initial. Aucun document n'a été téléchargé. Aucun modèle lourd n'a été lancé. Les index restent **25, 24, 3, 3 et 7**. Le disque a **4,8 Gio libres**.

Ajouts testés :

| Test | Résultat observé |
| --- | --- |
| `tests/test_preparation_corpus.py` | `PREPARATION_CORPUS_OK` |
| `tests/test_controles_securite.py` | `CONTROLES_SECURITE_OK` |
| `tests/test_protocoles_validation.py` | `PROTOCOLES_VALIDATION_OK` |
| `tests/test_tickets_simulation.py` | `TICKETS_SIMULATION_OK` |
| `tests/test_fusion_preuve.py` | `FUSION_PREUVE_OK` |
| `tests/test_registre_corpus.py` | `REGISTRE_CORPUS_OK` |
| `tests/test_api_fastapi.py` | `API_FASTAPI_OK` |

Le lot de fiches refuse une empreinte en double et une version répétée. Une photo rattachée reste `PENDING_HUMAN_VALIDATION` et sa description n'est pas indexée. Les cibles KSB, Grundfos, Sulzer, Ziehl-Abegg, ebm-papst et Systemair portent le statut `a_rechercher`. `data/corpus/inventaire.json` contient zéro document réel.

Les sources validées de même sujet et de valeurs différentes donnent `AMBIGUITE`, sans choisir une valeur. Une citation sans document ou sans page est écartée. Un jeton de ticket déjà consommé est refusé, y compris après annulation. L'action `pilotage_machine` est refusée. FastAPI refuse un champ `tool`.

`protocole_vlm` sur `data/partie_2/photos/` renvoie `BLOQUE` et `resultat_vlm: null`. Sans jugements, nDCG@5 et MRR@10 restent `null`. MCP et le bot restent `BLOQUE`.

Fichiers ajoutés : `src/preparation_corpus.py`, `src/protocoles_validation.py`, `data/corpus/inventaire.json`, `docs/PREPARATION_CORPUS.md`, `docs/PROTOCOLES_VALIDATION_REELLE.md`, et les trois tests correspondants. Fichiers étendus : `src/registre_corpus.py`, `src/fusion_preuve.py`, `src/tickets_simulation.py`, `tests/test_tickets_simulation.py`.

L1.1 reste bloqué : le corpus réel n'existe pas. La suite dépend des documents autorisés, d'une photographie autorisée, de 8 Gio libres, puis des paquets et du jeton qui n'ont pas été installés.

## 11. Recherche de corpus réel — 4 décembre 2026

Le détail est dans `docs/RAPPORT_INTEGRATION_CORPUS_REEL.md`. Treize candidats sont décrits dans `data/corpus/candidats.json`. Douze restent `AUTORISATION_A_CONFIRMER` : les pages STÜBBE et Grundfos, le miroir FB Bombas sous CC BY-ND 4.0, et les manuels Twin City IM-995 et Aerovent IM-140 n'accordent pas l'extraction ni l'indexation. Le README du miroir FB Bombas demande un accord pour les extraits, et son code MTEC-01/01 ne correspond pas au MTEC-03/00 de la page fabricant.

TM 5-2044 est un manuel de pompe centrifuge de 1946. La page Wikimedia Commons consultée le constate dans le domaine public aux États-Unis, 17 USC § 105. Il n'a pas été téléchargé : le disque n'a plus que **2,1 Gio libres**, le fichier annoncé fait 11,22 Mo et c'est une numérisation, Tesseract est absent, et aucun modèle d'embedding n'a été chargé.

Tests de cette étape : `CANDIDATS_CORPUS_OK` et `INTEGRATION_FICTIVE_OK`, plus les suites registre, fusion, tickets, FastAPI et protocoles déjà vertes. Index relus : **25, 24, 3, 3, 7**. Collection de maintenance : **0**. Streamlit répond `ok`. FastAPI MaintiDoc est arrêtée. Docker occupe toujours le port 8000 et n'a pas été modifié.

L'application n'est pas terminée. L1.1 reste `BLOCKED_EXTERNAL_DEPENDENCY`.

## 12. Tickets, transports et bot — 4 décembre 2026

Le paquet `mcp` reste absent. PyPI indique la version 2.3.0, roue de 368 664 octets, avec notamment `httpx2` 2.17.2, `mcp-types` 2.3.0, `sse-starlette` 3.7.1 et `pyjwt` 2.15.1. Ces paquets n'ont pas été installés. Aucun client MCP n'a parlé à un serveur MCP. Le statut du serveur MCP est `BLOCKED_EXTERNAL_DEPENDENCY`.

Le serveur fictif émet maintenant lui-même le jeton, après un brouillon et une approbation. Une empreinte calculée par le client est refusée. Le rejeu exact d'une création réussie renvoie le même ticket. Après annulation, le jeton est refusé. Un jeton expiré, un autre utilisateur, un contenu modifié et un équipement absent du registre `EQ-DEMO-` sont refusés. L'action `pilotage_machine` reste refusée par LangGraph.

L'API publique conserve seulement `GET /health` et `POST /ask`. Les routes de démonstration vivent dans une application FastAPI séparée, essayée avec `TestClient`, et ne sont pas démarrées. L'en-tête `X-Utilisateur-Demo` n'est pas une authentification publiable.

La page Streamlit « Démonstration » est testée par `INTERFACE_DEMONSTRATION_OK` sur un harnais qui ne charge pas le modèle documentaire. Le processus déjà lancé sur le port 8501 n'a pas été redémarré : la mémoire libre était d'environ 4 300 pages. Il répond toujours `ok`, avec le code chargé avant cette page.

Le bot n'est pas connecté. `BOT_DEMONSTRATION_OK` couvre la validation d'événement, deux identités de canal, le refus d'injection, le brouillon sans création et le limiteur. Aucun jeton Telegram ou Discord n'est utilisé.

Disque mesuré après ces tests : **2,3 Gio libres**, 99 %. Index : **25, 24, 3, 3, 7**. Collection de maintenance : **0**. Aucun document candidat n'a changé de statut. Aucun commit.

| Test | Résultat |
| --- | --- |
| `tests/test_tickets_metier.py` | `TICKETS_METIER_OK` et `MCP_PROTOCOLE_NON_EXECUTE` |
| `tests/test_tickets_simulation.py` | `TICKETS_SIMULATION_OK` |
| `tests/test_transport_http_demonstration.py` | `TRANSPORT_HTTP_DEMONSTRATION_OK` |
| `tests/test_bot_demonstration.py` | `BOT_DEMONSTRATION_OK` |
| `tests/test_interface_demonstration.py` | `INTERFACE_DEMONSTRATION_OK` |
| Suites corpus, fusion, sécurité, FastAPI, protocoles | résultats inchangés, tous verts |

L'application n'est pas terminée. Les rapports de cette étape sont `docs/RAPPORT_MCP_LANGGRAPH.md`, `docs/RAPPORT_SECURITE_TICKETS.md`, `docs/RAPPORT_FASTAPI_DEMONSTRATION.md`, `docs/RAPPORT_STREAMLIT_DEMONSTRATION.md` et `docs/RAPPORT_BOT_PREPARATION.md`.

## 13. Validation d'intégration — 4 décembre 2026

Le détail est dans `docs/RAPPORT_VALIDATION_INTEGRATION_V3.md`.

Streamlit PID 82296, démarré le 3 décembre à 10:22, répond `ok` sur `127.0.0.1:8501`. `app.py` a été modifié le 4 décembre à 09:55. Le processus n'a pas été redémarré : 3 888 pages libres et 15 fichiers d'échange d'1 Gio. La page « Démonstration » n'est donc pas servie par ce processus.

`PARCOURS_LANGGRAPH_OK` et `PARCOURS_HTTP_OK` couvrent le scénario fictif. `ADAPTATEUR_MCP_OK` teste les contrats sans SDK. `MCP_CLIENT_REEL_ABSENT` : aucun client MCP n'a appelé de serveur MCP.

Disque avant ces tests : 2,3 Gio libres. Après : **1,3 Gio libres**. L'horodatage de `swapfile12` est passé à 09:59:38 pendant les tests. Ce fichier n'a pas été supprimé. Index : **25, 24, 3, 3, 7**. Collection de maintenance : **0**.

L'application n'est pas terminée. Le serveur MCP reste `BLOCKED_EXTERNAL_DEPENDENCY`.

## 14. Finalisation V3 — 9 décembre 2026

Le détail est dans `docs/RAPPORT_FINAL_VALIDATION_V3.md`.

Le disque a **13 Gio libres**. La mémoire reste saturée : environ 3 700 pages libres. Le paquet `mcp` est toujours absent et n'a pas été installé. Aucun client MCP n'a parlé à un serveur MCP.

Le processus Streamlit 82296 n'existe plus. Le port 8501 n'écoute pas. La page « Démonstration » est dans `app.py`, mais aucun serveur n'a été démarré.

`ADAPTATEUR_MCP_OK` et `MCP_CLIENT_REEL_ABSENT` ont été relus. `tests/test_tickets_metier.py` est resté bloqué en lecture de `pydantic/_migration.pyc` et a été arrêté. Les index ont ensuite été relus : **25, 24, 3, 3, 7**. La collection de maintenance contient **0** vecteur.

## 15. Session du 9 décembre, 10 h

Disque : **16 Gio libres**, 92 %. Pages libres : **4 017**. Le paquet `mcp` est absent. Le port 8501 n'écoute pas. Aucun processus de test résiduel n'a été trouvé.

Un import isolé de Pydantic a affiché `PYDANTIC 2.14.4` après 26 secondes. Les suites tickets, LangGraph, FastAPI et Streamlit n'ont pas été relancées. Streamlit n'a pas été démarré. Aucune dépendance n'a été installée. Les index n'ont pas été recomptés.

La commande locale `/confirmer` approuve le brouillon stocké et crée le ticket sans renvoyer le jeton. Un second appel renvoie le même ticket. `tests/test_bot_demonstration.py` a affiché `BOT_DEMONSTRATION_OK` en 46 secondes. Le bot reste non connecté.

## 16. MCP stdio — 9 décembre, 11 h

Python **3.11.18**. Le résolveur `pip` s'est arrêté pendant la lecture des paquets déjà installés, sans rien modifier. L'installation a été reprise depuis les wheels déjà téléchargés, avec `--no-index --no-deps`, uniquement dans `.venv`.

Paquets ajoutés : `mcp` **2.3.0**, `mcp-types` **2.3.0**, `sse-starlette` **3.7.1**, `PyJWT` **2.15.1**, `cryptography` **51.0.1**, `cffi` **2.1.1**, `pycparser` **3.12**. Inchangés : FastAPI **0.165.1**, Starlette **1.10.0**, Pydantic **2.14.4**, anyio **4.16.0**, httpx **0.28.1**, httpx2 **2.16.2**.

`src/serveur_mcp_tickets.py` parle MCP sur stdio et appelle `executer_outil`. L'identité vient de `MAINTIDOC_DEMO_USER`. Aucun port n'est ouvert. `tests/test_client_mcp_stdio.py` s'est terminé avec le code 0 en 18 minutes. Négociation observée : **2025-11-25**, serveur `maintidoc-tickets-fictifs`. Marqueurs : `MCP_NEGOCIATION_OK`, `MCP_IDEMPOTENCE_OK`, `MCP_REFUS_OK`, `MCP_EXPIRATION_OK`, `MCP_CLIENT_REEL_OK`, `MCP_SERVEUR_STDIO_OK`.

La même session a exercé `get_equipment_history`, `get_open_tickets` et `create_ticket`. Le brouillon ne crée rien. Le rejeu exact du ticket ouvert renvoie le même numéro. Refus observés : jeton vide, empreinte SHA-256 du client, `approved` ou `user_id` dans les arguments, `pilotage_machine`, contenu modifié, `demo-lecteur`, jeton de durée négative, rejeu après annulation. Les tickets restent `EQ-DEMO-` et portent la bannière fictive. Aucun système industriel n'a été contacté.

`serveur_mcp_operationnel()` reste `False` : l'adaptateur n'écoute pas. `protocole_mcp()` ne lance pas le client et garde `resultat` à `None`. La session réelle est celle du test stdio.

Les conteneurs E2S vus ensuite sont toujours démarrés, dont `e2s-validation-api` sain et `e2s-security-platform-backend-1`. `maintidoc-postgres` est sain. Lecture seule des index : **25, 24, 3, 3, 7**. Collection de maintenance : **0**.

Disque en fin de session : **14 Gio libres**, 53 %. Pages libres : **3 793** au relevé final, **2 439** au départ du test. Le port 8501 est fermé. Streamlit n'a pas été démarré. Aucun processus `serveur_mcp_tickets` ne reste.

Restent ouverts : authentification réelle avant toute mutation publique, bot non connecté, page Démonstration non servie tant que la mémoire reste à ce niveau, corpus de maintenance non ingéré, VLM, nDCG, BGE-M3 et Qdrant.

## 17. Workflow MCP et bot — 9 décembre, 18 h

Statuts séparés :

- SDK installé : `mcp` 2.3.0, inchangé dans cette session.
- Protocole testé : la batterie stdio de 18 minutes n'a pas été relancée. Le graphe l'a renégocié : `WORKFLOW_MCP_OK 2025-11-25`.
- Serveur actuellement actif : non. Le processus stdio a vécu le temps du test, puis s'est arrêté. Aucun port n'écoute pour MaintiDoc.
- Workflow intégré et testé : oui. `construire_graphe_mcp` appelle `session.appeler`. Il ne passe pas par les méthodes locales de `construire_graphe`.

`tests/test_workflow_mcp_langgraph.py` s'est terminé avec le code 0 en environ 90 minutes. Le graphe a lu l'historique fictif, préparé un brouillon sans ticket, créé un ticket, rejoué le même numéro, refusé une identité déclarée différente de `MAINTIDOC_DEMO_USER`, refusé `user_id` dans les arguments, refusé `pilotage_machine` et refusé un contenu modifié. `SECURITE_IDENTITE_OK` couvre en plus le jeton d'un autre utilisateur, le titre changé, le jeton vide, l'empreinte cliente, l'expiration et l'équipement non fictif. `X-Utilisateur-Demo` n'est pas dans `src/api_maintidoc.py`.

Le bot n'a ni SDK Telegram ou Discord, ni jeton. Il reste non connecté. `BOT_DEMONSTRATION_OK` ajoute `/question` sans modèle et sans réponse inventée, `/photo` sans VLM, et le refus d'un `user_id` ou `approved` glissé dans l'événement. Historique, tickets, brouillon, confirmation et annulation passent toujours par `ServeurSimulation`.

Streamlit MaintiDoc n'a pas été démarré. Le port 8501 est déjà pris par une autre application (`dashboard/app.py`, hors de ce dépôt). Pages libres en fin de session : **4 555**. Le harnais en processus a affiché `INTERFACE_DEMONSTRATION_OK` : brouillon, approbation, annulation et lecteur. Ce n'est pas un serveur sur 8501.

Index relus une fois, en lecture seule : **25, 24, 3, 3, 7**. Collection de maintenance : **0**. Disque : **11 Gio libres**. Aucun conteneur E2S n'a été modifié.

Restent ouverts : authentification réelle, jeton de bot, port 8501 libre, mémoire suffisante pour servir la page, corpus de maintenance, VLM, nDCG, BGE-M3 et Qdrant.
