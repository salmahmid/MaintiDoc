# Rapport — essai réel de FastAPI V1

Date : 3 décembre 2026. L'API a été démarrée avec la commande demandée, puis interrogée avec le RAG contrôlé. Aucun code n'a été modifié. Qwen2.5-VL n'a pas été appelé. Les conteneurs E2S n'ont pas été arrêtés.

## Services et ressources

Avant le démarrage :

| Élément | Mesure |
| --- | --- |
| Disque `/System/Volumes/Data` | 228 Gio, 179 Gio utilisés, 2,0 Gio disponibles, 99 % |
| Pages libres | 3 778, compresseur 422 706 pages |
| Échanges disque cumulés | 6 899 170 entrées, 8 485 127 sorties |
| PostgreSQL MaintiDoc | `maintidoc-postgres`, actif depuis 7 jours, sain |
| Ollama | 0.40.16, présent. Aucune génération visuelle |
| Streamlit | `http://127.0.0.1:8501/_stcore/health` répond `ok` |
| Port 8000 | Un conteneur E2S publie `0.0.0.0:8000`. Il n'a pas été modifié |

Le serveur MaintiDoc a tout de même pu écouter `127.0.0.1:8000`. Processus 40728. Au premier journal, deux requêtes étrangères, `GET /` et `GET /json/version`, ont reçu 404. Elles ne font pas partie de cet essai.

Après les questions :

| Élément | Mesure |
| --- | --- |
| Disque | 1,0 Gio disponible, 100 % |
| Pages libres | 3 529, compresseur 378 906 pages |
| Échanges disque cumulés | 6 936 879 entrées, 8 632 103 sorties |
| Processus API | toujours actif, mémoire résidente environ 35 Mo |
| `GET /health` | `{"status":"ok","service":"maintidoc","api":"v1","mode":"rag"}` |
| Streamlit | toujours `ok` |

La baisse d'espace libre, de 2,0 Gio à 1,0 Gio, dépasse la taille de ce processus. L'API est restée en marche parce qu'elle répond et qu'elle occupe peu de mémoire. Le disque, lui, est plein.

## Schéma observé

`GET /openapi.json` décrit `POST /ask`. Le corps exige `question`, une chaîne de 1 à 4 000 caractères. `document_id` est facultatif. Aucune autre propriété n'est acceptée. La réponse impose `mode_executed` égal à `rag`.

## Question présente dans le document

Requête envoyée, sans `document_id` :

« Quelle est la complexité par couche du mécanisme de self-attention dans le Transformer ? »

Réponse HTTP 200, temps annoncé par le service 0,016 s. Le premier appel a pris environ 10 s en tout, le temps de charger le service.

| Champ | Valeur observée |
| --- | --- |
| `mode_executed` | `rag` |
| `status` | `VERIFIEE` |
| `document_id` | `attention.pdf` |
| `answer` | Tableau 1, page 6, ligne Self-Attention (rang 1), colonne Complexity per Layer : O(n^{2} · d). Cette valeur est imprimée dans la cellule. |
| `warnings` | liste vide |
| Source | Document : attention.pdf. Page : 6. Tableau : 1. Ligne : Self-Attention (`table_1_page_6_row_01`). Colonne : Complexity per Layer. |
| Citation | identifiant `table_1_page_6_row_01`, statut `verifiee`, détail « valeur lue dans le JSON validé » |

La formule observée est `O(n^{2} · d)`. C'est la notation de la cellule validée. Le journal de cette requête porte `mode_executed: rag` et ne contient pas d'appel d'outil d'agent.

## Question absente

« Quelle est la température de l'huile ? »

HTTP 200. `mode_executed` vaut `rag`. `status` vaut `INSUFFICIENT_EVIDENCE`. Temps annoncé : 5,325 s.

Réponse observée : « La température de l'huile n'est pas mentionnée dans les passages fournis. L'information est absente des documents. »

`sources` et `citations_verified` sont vides. Aucune température n'est donnée. L'avertissement observé est : `table_2_page_8 (REVIEW_REQUIRED) : grille retirée du contexte, 13 ligne(s), tableau non validé`.

## Erreurs

| Requête | HTTP | Contenu observé |
| --- | --- | --- |
| Champ supplémentaire `mode` valant `agent` | 422 | `extra_forbidden` sur `body.mode`. Pas de pile d'appel |
| Question faite d'espaces | 422 | « La question est vide. » Pas de pile d'appel |
| `document_id` de 64 caractères hexadécimaux inconnu | 200 | « Ce document n'est pas interrogeable (état absent). », statut `INSUFFICIENT_EVIDENCE` |

Ces trois réponses ne contiennent ni `Traceback`, ni `psycopg`, ni `POSTGRES`, ni chemin `.env`.

## Index

Comptes relus en lecture seule après les requêtes : **25, 24, 3, 3 et 7**.

## Suite

L'API reste disponible sur `http://127.0.0.1:8000`. Streamlit reste sur le port 8501. Aucun commit n'a été créé.
