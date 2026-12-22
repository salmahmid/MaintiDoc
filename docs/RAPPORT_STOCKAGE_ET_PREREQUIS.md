# Rapport de stockage et prérequis

Date des mesures : 3 décembre 2026. Diagnostic en lecture seule. Aucun fichier n'a été supprimé, aucun modèle n'a été téléchargé, et aucune commande globale de nettoyage Docker n'a été lancée. Les conteneurs E2S n'ont pas été interrogés.

`docs/PLAN_CONFORMITE_MAINTIDOC.md` est présent et reste l'audit de conformité accepté. Ce rapport ne le remplace pas.

## 1. Occupation du disque

Volume de données mesuré avec `df` :

| Volume | Taille | Utilisé | Disponible | Occupation |
| --- | ---: | ---: | ---: | ---: |
| `/System/Volumes/Data` (`/dev/disk3s5`) | 228 Gio | 179 Gio | 3,1 Gio | 99 % |

Les espaces ci-dessous sont ceux qui servent à MaintiDoc. Leur somme ne s'ajoute pas une seconde fois aux 179 Gio : ils en font déjà partie. Le dépôt lui-même, sans `.venv`, représente environ 2 Mo.

## 2. Répartition

| Espace | Chemin | Mesure | Rôle |
| --- | --- | ---: | --- |
| Environnement Python | `/Users/hmid/Desktop/MaintiDoc/.venv` | 1,8 Gio | Exécution du projet. PyTorch y occupe 631 Mo |
| Dépôt hors environnement | `/Users/hmid/Desktop/MaintiDoc` sans `.venv` | environ 2 Mo | Code, documents, tests |
| Modèles Ollama | `/Users/hmid/.ollama/models` | 4,8 Gio | `qwen2.5:3b` et `qwen2.5vl:3b` |
| Cache Hugging Face | `/Users/hmid/.cache/huggingface` | 1,7 Gio | E5, CLIP utilisé, CLIP LAION non utilisé |
| Image Docker MaintiDoc | `pgvector/pgvector:pg16` | 669 Mo annoncés par Docker | Image du conteneur `maintidoc-postgres` |
| Données PostgreSQL | répertoire de données du conteneur MaintiDoc | 49 Mo | Volume `maintidoc_pgdata`. La base logique mesure 9,7 Mo |
| Cache pip | `/Users/hmid/Library/Caches/pip` | 64 Mo | Cache partagé de paquets, pas un dépôt du projet |
| Journaux | `/Users/hmid/Desktop/MaintiDoc/data/logs/journal_controle.jsonl` | 26 Ko | Journal des contrôles |
| Caches Python du code | `__pycache__` sous `src/` et `tests/` | 420 Ko | Fichiers recréés à l'import |
| Documents et images | `/Users/hmid/Desktop/MaintiDoc/data` | 1,1 Mo | Article, extractions, tests synthétiques, avertissements Partie II |

Détail des modèles, en octets des fichiers résolus :

| Modèle | Octets | Usage dans le code |
| --- | ---: | --- |
| Ollama `qwen2.5vl:3b` | 3 200 628 170 | VLM du module photo. Non chargé pendant ce diagnostic |
| Ollama `qwen2.5:3b` | 1 929 913 289 | Génération du RAG et de l'agent |
| `openai/clip-vit-base-patch32` | 1 214 021 464 | Index image des trois figures |
| `laion/CLIP-ViT-B-32-laion2B-s34B-b79K` | 605 143 316 | Présent dans le cache, non chargé par le code |
| `intfloat/multilingual-e5-small` | 22 153 046 | Embeddings des cinq index |

`data/` se répartit ainsi : `attention.pdf` 560 Ko, `data/extracted` 444 Ko, `data/tests-ingestion` 60 Ko, `data/logs` 28 Ko, `data/partie_2` 12 Ko, `data/staging` vide. Il n'y a ni manuel de maintenance, ni photographie d'équipement, ni jeu de données volumineux.

Le conteneur `maintidoc-postgres` est démarré depuis sept jours et son contrôle de santé est positif. Son volume n'est pas visible comme dossier macOS : Docker Desktop le garde dans sa machine virtuelle. La taille retenue est donc celle lue dans le conteneur, 49 Mo, et non une estimation du disque virtuel Docker entier.

## 3. Classement

### À conserver

- `/Users/hmid/Desktop/MaintiDoc/.venv` : le supprimer oblige à réinstaller toutes les dépendances, avec un téléchargement que le disque actuel ne peut pas accueillir.
- `/Users/hmid/.ollama/models/manifests/registry.ollama.ai/library/qwen2.5/3b` et le blob associé : le RAG et l'agent s'arrêtent sans ce modèle.
- `/Users/hmid/.ollama/models/manifests/registry.ollama.ai/library/qwen2.5vl/3b` et le blob associé : le module photo n'a pas d'autre modèle.
- `models--intfloat--multilingual-e5-small` et `models--openai--clip-vit-base-patch32` : les index existants en dépendent.
- L'image `pgvector/pgvector:pg16`, le conteneur `maintidoc-postgres` et le volume `maintidoc_pgdata` : ils portent les cinq index.
- `data/attention.pdf`, `data/extracted/`, le code de `src/`, `app.py` et les tests.
- `data/logs/journal_controle.jsonl` : 26 Ko, trace des essais déjà réalisés.

### Potentiellement supprimables après validation

| Chemin | Espace récupérable | Conséquence | Reconstruction |
| --- | ---: | --- | --- |
| `/Users/hmid/.cache/huggingface/hub/models--laion--CLIP-ViT-B-32-laion2B-s34B-b79K` | 605 143 316 octets, environ 577 Mio | Aucun appel du code actuel ne charge ce modèle. Le CLIP utilisé reste `openai/clip-vit-base-patch32` | Nouveau téléchargement du même dépôt, à éviter tant que le disque est plein |
| `/Users/hmid/Library/Caches/pip` | 64 Mo | Cache partagé. Une prochaine installation de paquet retélécharge les archives absentes | `pip` le reconstruit si le réseau et l'espace le permettent |
| `__pycache__` de `src/` et `tests/` | 420 Ko | Négligeable. Python le recrée | Automatique au prochain import |
| `data/logs/journal_controle.jsonl` | 26 Ko | Perte de l'historique des contrôles. Gain inutile pour le disque | Non reconstruit |

La seule suppression MaintiDoc qui libère un volume visible est le CLIP LAION, environ 577 Mio. Elle ne fait pas passer le disque de 3,1 Gio libres à 8 Gio. Le reste du manque se trouve hors des dossiers mesurés ici. Ces dossiers n'ont pas été inspectés.

### À ne pas toucher

- Les cinq tables PGVector et le volume `maintidoc_pgdata`.
- Les deux modèles Ollama utilisés.
- E5 et le CLIP OpenAI.
- L'environnement `.venv`.
- Les JSON validés, l'article et le module photo.
- Tout conteneur, image ou volume E2S.
- `docker system prune`, `docker volume prune` et toute commande globale : elles ne distinguent pas MaintiDoc des autres projets.

## 4. Risques

- Avec 3,1 Gio libres, un téléchargement de BGE-M3, dont les poids publics sont de l'ordre de 2 Gio, peut remplir le disque avant la fin.
- L'image Qdrant n'est pas présente. La tirer maintenant ajoute une image et un volume sur le même disque.
- Supprimer `.venv`, E5, CLIP OpenAI ou un modèle Qwen pour faire de la place interrompt le prototype, et la réinstallation demande encore plus d'espace temporaire.
- Supprimer le volume PostgreSQL efface les index 25, 24, 3, 3 et 7. Ils ne sont pas régénérés par un simple redémarrage.
- Le cache pip est partagé. Le vider peut ralentir d'autres installations, pas seulement MaintiDoc.
- Le fichier `data/tests-ingestion/registre.json` dit encore que deux notices synthétiques sont indexées. La collection `data_maintidoc_documents_texte` avait été relue à 0 vecteur dans l'audit de conformité. Ce décalage n'occupe pas de place, mais il ne faut pas le prendre pour un corpus.

## 5. Recommandations

1. Ne rien télécharger et ne rien supprimer tant qu'un chemin précis n'a pas été autorisé.
2. Si une seule suppression MaintiDoc est acceptée, limiter l'effacement au cache LAION, soit environ 577 Mio. Cela laisse ensuite autour de 3,7 Gio libres, encore insuffisant pour BGE-M3.
3. Atteindre au moins 8 Gio libres avant tout poids BGE-M3 ou toute image Qdrant. Le choix des fichiers hors MaintiDoc appartient à l'utilisateur. Ce diagnostic ne désigne aucun autre projet.
4. Garder PostgreSQL, Streamlit, Ollama et `.venv` en fonctionnement.
5. Traiter FastAPI comme un petit ajout logiciel, seulement après un contrôle d'espace immédiatement avant l'installation, et sans retirer Streamlit.
6. Repousser BGE-M3 et Qdrant après le seuil de 8 Gio et après l'arrivée de documents autorisés.

## 6. Feuille de route

La feuille de route originale du Pr. Mohamed Youssfi est absente du dépôt. La recherche de noms de fichiers, jusqu'à trois niveaux sous `Desktop`, `Documents` et `Downloads`, n'a pas trouvé de document à son nom. Le seul nom contenant « roadmap » est un fichier de la plateforme E2S. Il n'a pas été ouvert et il ne tient pas lieu de feuille de route MaintiDoc.

Le plan de conformité reste donc fondé sur les exigences écrites dans la mission du 3 décembre 2026.

## 7. Prochaines étapes, sans les commencer

| Ordre | Étape | Prérequis | État du disque |
| --- | --- | --- | --- |
| 1 | Corpus : 30 à 50 documents autorisés, pompes centrifuges et ventilateurs industriels | Fichiers, licence et droit d'indexation pour chaque document. Registre `autorise_indexation` seulement | Mesurer la taille réelle avant copie. Pas de téléchargement de modèle |
| 2 | Registre `data/registre/corpus_maintenance.json` | Les documents de l'étape 1. Aucune fiche inventée | Négligeable |
| 3 | FastAPI devant le service existant | Accord explicite. Contrôle que l'installation laisse au moins 2 Gio libres. Streamlit conservé | Paquets petits, mais refusés si le disque passe sous ce plancher |
| 4 | BGE-M3 dans une collection nouvelle | Au moins 8 Gio libres juste avant le téléchargement. Les cinq index restent en 384 dimensions | Refusé aujourd'hui : 3,1 Gio libres |
| 5 | Qdrant dans un volume neuf | Même seuil de 8 Gio. Ne pas recréer `maintidoc-postgres` ni supprimer `maintidoc_pgdata` | Image absente, non tirée |
| 6 | Photos, recherche texte-image et reranking | Corpus indexé, photographie autorisée, et le seuil de disque revu | Déjà hors de cette mission |

FastAPI peut envelopper le RAG actuel avant BGE-M3. Elle ne rend pas le prototype conforme : la conformité attend le corpus, BGE-M3 et Qdrant. L'ordre ci-dessus place donc les documents avant les nouveaux magasins.

## 8. Vérifications

Index relus en lecture seule :

| Table | Vecteurs |
| --- | ---: |
| `data_chunks` | 25 |
| `data_maintidoc_table_embeddings` | 24 |
| `data_maintidoc_image_embeddings` | 3 |
| `data_maintidoc_figure_text_embeddings` | 3 |
| `data_maintidoc_figure_description_embeddings` | 7 |

`http://127.0.0.1:8501/_stcore/health` a répondu `ok`. Streamlit n'a pas été redémarré. Le RAG, l'agent et le module photo n'ont pas été modifiés.

## 9. Opérations qui exigent une autorisation explicite

1. Supprimer le cache LAION `models--laion--CLIP-ViT-B-32-laion2B-s34B-b79K`.
2. Vider `/Users/hmid/Library/Caches/pip`.
3. Choisir, hors de ce dépôt, les fichiers qui permettraient d'atteindre 8 Gio libres.
4. Installer FastAPI.
5. Télécharger BGE-M3.
6. Installer ou démarrer Qdrant.
7. Déposer des documents de maintenance et décider de leur autorisation.

Aucune de ces opérations n'a été exécutée.
