# MaintiDoc

MaintiDoc est un assistant documentaire universitaire. Il répond à des questions sur un article technique en s'appuyant sur le texte, les tableaux validés et les figures validées, puis il indique la source de chaque affirmation.

Le document de référence de la Partie I est `data/attention.pdf`, l'article *Attention Is All You Need*. Un second parcours permet d'indexer le texte d'un nouveau PDF dans une collection séparée.

## Objectifs de la Partie I

- Extraire et découper le PDF de référence.
- Indexer le texte avec des vecteurs E5 dans PostgreSQL/PGVector.
- Valider manuellement deux tableaux et trois figures, puis les rendre interrogeables.
- Répondre avec un RAG contrôlé, des citations vérifiées et un refus lorsque la preuve manque.
- Comparer ce mode à un agent LangChain expérimental.
- Permettre l'ingestion textuelle d'un nouveau PDF sans mélanger ses vecteurs avec ceux de l'article.

La Partie II, les connecteurs externes et l'ajustement des modèles ne font pas partie de cet état.

## Architecture générale

```text
PDF
 ├─ texte ─────────────► découpage ► E5 ► data_chunks
 ├─ tableaux validés ──► cellules ► E5 ► data_maintidoc_table_embeddings
 └─ figures validées ──► légendes et descriptions ► E5
                         images CLIP (index conservé, non utilisé pour le classement)

Question
 └─ Service.executer
     ├─ mode rag   : preuves structurées, recherche hiérarchique, Qwen2.5:3b, contrôle des citations
     └─ mode agent : agent LangChain expérimental, puis le même contrôle
```

Le service commun est `src/service_maintidoc.py`. L'interface `app.py` l'appelle sans dupliquer le raisonnement. Les cinq index de l'article restent distincts de la collection `data_maintidoc_documents_texte`, réservée aux nouveaux PDF.

## Technologies utilisées

| Rôle | Composant retenu |
| --- | --- |
| Langage | Python 3.11.18 |
| Interface | Streamlit 1.67.0 |
| Découpage et index | LlamaIndex Core 0.14.26 |
| Vecteurs texte | `intfloat/multilingual-e5-small`, 384 dimensions |
| Vecteurs image | `openai/clip-vit-base-patch32`, 512 dimensions |
| Base | PostgreSQL 16 avec PGVector, image `pgvector/pgvector:pg16` |
| Génération | Ollama 0.40.16, modèle `qwen2.5:3b` |
| Descriptions de figures | `qwen2.5vl:3b`, puis validation humaine |
| Agent | LangChain 1.5.2, LangGraph 1.2.24, `langchain-ollama` 1.1.0 |
| PDF | PyMuPDF 2.2 |

Les versions sont celles installées dans `.venv` au moment des tests du 30 novembre 2026. CLIP est indexé, mais le classement unifié utilise les légendes et descriptions textuelles.

## Prérequis matériels et logiciels

Les tests de cette livraison ont été exécutés sur macOS arm64 avec 16 Gio de mémoire. Prévoir un environnement proche :

- Python 3.11 ;
- Docker, pour le seul conteneur `maintidoc-postgres` ;
- Ollama, avec les deux modèles déjà présents localement : `qwen2.5:3b` et `qwen2.5vl:3b` ;
- environ 16 Gio de RAM, car l'embedding E5 et la génération tournent sur la machine.

Aucun nouveau modèle n'a été téléchargé pour cette livraison.

## Installation et configuration locale

```bash
cd MaintiDoc
python3.11 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env
```

Renseigner dans `.env` les variables `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`, `POSTGRES_HOST` et `POSTGRES_PORT`. Le fichier d'exemple contient des noms locaux et un mot de passe à remplacer. Ne pas le versionner : `.env` est ignoré par `.gitignore`.

Les modèles E5 et CLIP sont lus depuis le cache Hugging Face. Pour forcer l'usage du cache :

```bash
export HF_HUB_OFFLINE=1
export TRANSFORMERS_OFFLINE=1
```

## Démarrage de PostgreSQL et d'Ollama

Depuis le dossier du projet, cette commande ne démarre que le service déclaré dans `docker-compose.yml` :

```bash
docker compose up -d
```

Le conteneur s'appelle `maintidoc-postgres`. Ses données restent dans le volume Docker `maintidoc_pgdata`. Le script `docker/init-vector.sql` active l'extension `vector` au premier démarrage. Si le port 5432 est déjà occupé par un autre projet, changer `POSTGRES_PORT` dans `.env` plutôt que d'arrêter l'autre projet.

Vérifier Ollama sans retélécharger les modèles :

```bash
ollama list
```

Les noms attendus sont `qwen2.5:3b` et `qwen2.5vl:3b`. Si le serveur n'écoute pas sur `http://127.0.0.1:11434`, le lancer avec `ollama serve`.

## Démarrer Streamlit

```bash
.venv/bin/streamlit run app.py --server.port 8501 --server.address 127.0.0.1
```

L'interface est alors disponible sur `http://127.0.0.1:8501`. La barre latérale propose les pages Questions, Documents et Technique.

## Les deux modes

Le mode par défaut est **RAG contrôlé**. Il cherche d'abord une cellule validée ou une relation de figure validée. Sinon, il interroge les index dans un ordre hiérarchique, demande une réponse à `qwen2.5:3b` et vérifie que chaque citation recopie une preuve. Une information absente reçoit le statut `INSUFFICIENT_EVIDENCE`.

Le mode **Agent LangChain** est expérimental. Le modèle choisit parmi cinq outils, puis le contrôleur vérifie le résultat. Il est disponible seulement pour `attention.pdf`. Sur un PDF ajouté, l'interface le masque : ses outils ne sont pas limités au document sélectionné.

Le repli automatique vers le RAG est désactivé. Un échec d'agent reste un échec d'agent.

## Charger et indexer un PDF

1. Ouvrir la page Documents.
2. Déposer un PDF de 20 Mo au plus. Le fichier est copié sous `data/documents/` avec un nom dérivé de son empreinte.
3. Vérifier l'état `EN_ATTENTE_INDEXATION`.
4. Lancer **Indexer le texte**.

L'indexation lit le texte, le découpe et l'ajoute à `data_maintidoc_documents_texte`. Elle ne modifie pas les cinq index de l'article. Les tableaux et les figures du nouveau PDF ne sont pas validés : une réponse sur ce document le signale.

`attention.pdf` apparaît déjà dans la liste. Il ne doit pas être redéposé ni réindexé.

## Consulter les sources

Sur la page Questions, chaque réponse affiche son statut et ses citations : fichier, page, tableau ou figure, et résultat du contrôle (`verifiee` ou `non verifiable`). La page Documents montre les pages, les figures et le statut des tableaux. Table 2 reste `REVIEW_REQUIRED` et ne sert pas de source structurée.

## Commandes de tests

```bash
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 \
  .venv/bin/python tests/test_interface.py

HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 \
  .venv/bin/python tests/test_etat_final.py

HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 \
  .venv/bin/python tests/test_ingestion_texte.py
```

Le troisième test crée des PDF synthétiques, les indexe dans la collection séparée, puis supprime ces vecteurs. Les cinq index historiques doivent rester à 25, 24, 3, 3 et 7.

## Structure des dossiers

```text
app.py                  interface Streamlit
requirements.txt        versions Python mesurées
docker-compose.yml      conteneur PostgreSQL du projet
docker/init-vector.sql  activation de PGVector
src/                    lecture, indexation, RAG, agent, ingestion
tests/                  contrôles unitaires, état final et ingestion
data/attention.pdf      article de référence
data/extracted/         texte, images, tableaux et validations
data/documents/         copies internes des PDF ajoutés
data/registre/          état d'indexation des PDF ajoutés
data/logs/              journal des contrôles
docs/                   note technique, démonstration et rapport
```

`data/staging/`, `data/documents/`, `data/registre/` et `data/tests-ingestion/` sont ignorés par Git lorsqu'un dépôt sera initialisé. Le dossier de travail n'est pas encore un dépôt Git.

## Limitations connues et prochaines étapes

- Un seul PDF, `attention.pdf`, possède des tableaux et des figures validés. Les mesures ne se généralisent pas à d'autres documents.
- Table 2 n'est pas validée et n'a aucun vecteur dans l'index des tableaux.
- L'index CLIP existe, mais il n'intervient pas dans le classement des réponses.
- L'agent `qwen2.5:3b` peut n'appeler aucun outil ou choisir le mauvais outil. Son résultat n'est pas une référence fiable.
- Un nouveau PDF est interrogeable par son texte seulement.
- La validation visuelle dans un navigateur graphique reste à faire avec la checklist de `docs/rapport_tests_partie_1.md`.
- Le projet n'a pas encore d'historique Git. L'initialiser fait partie des prochaines étapes, avant toute sauvegarde distante.

La procédure de démonstration est dans `docs/demo_partie_1.md`. Le détail technique et les mesures sont dans `docs/note_technique_partie_1.md` et `docs/rapport_tests_partie_1.md`.
