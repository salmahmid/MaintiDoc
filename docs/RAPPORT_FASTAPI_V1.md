# Rapport FastAPI V1

Date : 3 décembre 2026. L'API locale expose le RAG contrôlé déjà en place. Elle n'ouvre pas de route pour l'agent LangChain. Streamlit, le RAG, le module photo et les index n'ont pas été modifiés.

## Installation

Avant l'installation, `df` indiquait 3,0 Gio disponibles sur 228 Gio, soit 99 %. Les paquets déjà présents satisfaisaient les exigences de `fastapi==0.165.1` : Starlette 1.10.0, Pydantic 2.14.4, AnyIO 4.16.0, Uvicorn 0.55.0. L'essai à blanc ne proposait aucune mise à jour de ces paquets.

L'installation a ajouté deux distributions, et rien d'autre :

| Paquet | Version | Taille installée |
| --- | --- | ---: |
| `fastapi` | 0.165.1 | 1,9 Mo, plus 56 Ko de métadonnées |
| `opentelemetry-api` | 1.45.3 | 540 Ko, plus 36 Ko de métadonnées |

`opentelemetry-api` est une dépendance déclarée de FastAPI 0.165.1. Ce n'est pas un modèle. Les roues font 159 Ko et 60 Ko.

Après l'installation, `df` indiquait 2,0 Gio disponibles, toujours 99 %, et toujours 179 Gio utilisés à l'affichage arrondi. La baisse d'un gio libre dépasse largement les 2,5 Mo installés. Elle vient du reste de la machine pendant la même fenêtre, pas des deux paquets.

`requirements.txt` contient maintenant `fastapi==0.165.1`. Uvicorn était déjà installé et n'a pas été réinstallé.

## API

Fichier : `src/api_maintidoc.py`.

| Route | Rôle |
| --- | --- |
| `GET /health` | Répond `ok`, service `maintidoc`, API `v1`, mode `rag`. Ne charge ni E5 ni Ollama |
| `POST /ask` | Appelle `Service.executer` avec `mode="rag"` et `autoriser_repli=False` |

Le corps de `/ask` accepte `question` et, facultativement, `document_id`. La question est exigée, tronquée des espaces, et limitée à 4 000 caractères. L'identifiant vaut `attention.pdf` ou une empreinte SHA-256. Tout autre champ, y compris `mode`, est refusé. Il n'existe pas de route `/agent`.

Une réponse du service dont `mode_executed` n'est pas `rag` n'est pas renvoyée au client. Une exception devient une erreur HTTP 500 dont le texte ne reprend pas le message d'origine. Les statuts métier du RAG, comme `VERIFIEE` ou `INSUFFICIENT_EVIDENCE`, restent des réponses HTTP 200.

Lancement local, non démarré pendant ce contrôle :

```bash
/Users/hmid/Desktop/MaintiDoc/.venv/bin/python -m uvicorn api_maintidoc:application --app-dir src --host 127.0.0.1 --port 8000
```

## Tests

Commande :

```bash
/Users/hmid/Desktop/MaintiDoc/.venv/bin/python tests/test_api_fastapi.py
```

Résultat observé : `API_FASTAPI_OK`.

Le client de test remplace le service par un double. Aucune question n'a été envoyée à Qwen, et aucun fragment n'a été réindexé. Les contrôles observés sont :

- `GET /health` renvoie le JSON V1.
- `POST /ask` appelle le mode `rag`, sans repli, et retire `tools_called` ainsi que `reponse_brute`.
- Un identifiant SHA-256 est transmis tel quel.
- Une question vide, trop longue, un champ `mode` ou un chemin de document sont refusés en 422.
- `POST /agent` répond 404 et `GET /ask` répond 405.
- Une exception du service répond 500 sans recopier le texte de l'exception.
- Une réponse marquée `agent` est rejetée et son texte n'apparaît pas.
- Un statut `INSUFFICIENT_EVIDENCE` est rendu en HTTP 200, avec son avertissement.

## Index et Streamlit

Comptes relus en lecture seule après les tests : **25, 24, 3, 3 et 7**.

`http://127.0.0.1:8501/_stcore/health` a répondu `ok`. Streamlit n'a pas été redémarré.

## Fichiers

- `requirements.txt` : ligne `fastapi==0.165.1`.
- `src/api_maintidoc.py` : API créée.
- `tests/test_api_fastapi.py` : tests créés.
- `docs/RAPPORT_FASTAPI_V1.md` : ce rapport.

Aucun commit n'a été créé.
