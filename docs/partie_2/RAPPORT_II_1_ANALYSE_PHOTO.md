# Rapport II.1 — Tests techniques de l'analyse photo

Date des essais : 3 décembre 2026. Le module `src/analyser_photo_equipement.py` existait déjà. Il n'a pas été réécrit. Aucun appel n'a été envoyé à `qwen2.5vl:3b`. Aucune photographie d'équipement n'a été déposée. Aucun modèle n'a été téléchargé.

Ces tests contrôlent le format, le schéma et les refus. Ils ne mesurent pas la reconnaissance visuelle du VLM.

## Tests exécutés

Commande, avec le Python du projet :

```bash
/Users/hmid/Desktop/MaintiDoc/.venv/bin/python tests/test_analyse_photo.py
```

Les images sont dessinées dans un répertoire temporaire et portent le marquage `TEST SYNTH`. Le client Ollama est une fonction Python qui renvoie un JSON fixe. Pillow 13.0.0 et Pydantic 2.14.4 sont ceux de `.venv`.

| Contrôle | Résultat observé |
| --- | --- |
| PNG 96×64 | Accepté, chemin `synthetique.png`, identifiant égal au SHA-256 du fichier |
| JPEG 96×64 et JPEG 32×32 (extension `.jpeg`) | Acceptés |
| Fichier `.png` contenant du texte | Refus `format_reel` |
| PNG tronqué, signature seule | Refus `corrompue` |
| Fichier `.gif` | Refus `extension` |
| PNG réel avec limite abaissée à 16 octets | Refus `taille` |
| PNG 16×16, côté inférieur à 32 | Refus `dimensions` |
| PNG 96×64 avec côté maximum abaissé à 48 | Refus `dimensions` |
| PNG 96×64, 6 144 pixels, budget abaissé à 1 000 | Refus `dimensions` après correction |
| Fichier hors du répertoire, y compris via `..` | Refus `chemin` |
| `data/extracted/images/figure_1_page_3.png` | Refus `chemin`, client simulé non appelé |
| Écriture dans `descriptions_validated` ou dans `data/extracted` | Refus `destination` |
| `URLError` et `TimeoutError` du client simulé | `OllamaIndisponible` |
| Prose, JSON coupé, tableau JSON | `ReponseVlmIllisible` |
| JSON limité à `readable_labels` | Brouillon produit, autres champs vides, incertitudes explicites |
| Schéma Pydantic | Statut forcé ; modèle, chemin absolu, `..`, identifiant court, durée négative et champ supplémentaire refusés |
| Étiquette renvoyée par le client | `TEST SYNTH SN-4401/B` conservée telle quelle |
| Interprétation | Reste marquée dans la description ; ajoutée aux incertitudes ; absente des composants et des étiquettes |
| Statut | `PENDING_HUMAN_VALIDATION`, y compris si le client simulé envoie `VALIDATED` |
| Relecture humaine | `requires_human_validation` reste `true` |
| PGVector | Aucun import `psycopg`, `llama_index` ou `sqlalchemy` dans le module |
| Fichiers de la Partie I | Empreintes de `data/extracted` et de `data/partie_2` inchangées |

La sortie finale, observée deux fois de suite après correction, est :

```text
ANALYSE_PHOTO_OK
INDEX {'data_chunks': 25, 'data_maintidoc_table_embeddings': 24, 'data_maintidoc_image_embeddings': 3, 'data_maintidoc_figure_text_embeddings': 3, 'data_maintidoc_figure_description_embeddings': 7}
```

Le premier passage, avant correction, s'est arrêté sur le budget de pixels. Le deuxième s'est arrêté sur une comparaison de chemin non résolu dans le test, puis le test a été ajusté. Les deux exécutions suivantes ont réussi.

## Défaut corrigé

Avec un budget de 1 000 pixels, Pillow ouvrait le PNG de 6 144 pixels en comparant sa taille au double de `Image.MAX_IMAGE_PIXELS`. Il levait `DecompressionBombError` avant le contrôle du module. Une image valide était alors refusée avec le motif `corrompue` et le message « Image illisible ».

`_dimensions` lit maintenant l'en-tête sans cette limite globale, applique le refus `dimensions`, puis décode les pixels seulement si la taille est acceptée. La limite Pillow du processus est restaurée ensuite. Le test vérifie cette restauration.

## Modifications

- `src/analyser_photo_equipement.py` : seule `_dimensions` a changé.
- `tests/test_analyse_photo.py` : suite créée.
- `docs/partie_2/RAPPORT_II_1_ANALYSE_PHOTO.md` : ce rapport.

Le JSON écrit par le test reste dans un répertoire temporaire. `data/partie_2/resultats/` contient toujours seulement son avertissement. Le brouillon simulé n'a pas de champ `defect`, même si le client en envoie un.

## Ressources

Mesure prise avant l'exécution, sans arrêter Streamlit, PostgreSQL ni Ollama :

- disque de données : 228 Gio, 178 Gio utilisés, 6,4 Gio disponibles, 97 % ;
- mémoire physique : 16 Gio ;
- pages libres : 4 234, soit environ 66 Mio ;
- pages du compresseur : 414 741 ;
- échanges disque déjà nombreux : 4 488 391 entrées et 5 815 494 sorties.

Aucun fichier n'a été supprimé pour faire de la place. Le modèle `qwen2.5vl:3b` n'a pas été appelé.

## Limites non testées

- La qualité de lecture du VLM. Les étiquettes vérifiées sont celles du client simulé, pas des pixels.
- Une photographie d'équipement réelle, un voyant, un câble ou une étiquette industrielle.
- Le plafond par défaut de 8 Mio. Le refus de taille a été observé avec une limite de 16 octets sur un petit PNG valide.
- Le plafond par défaut de 12 millions de pixels et le côté maximum de 4 096. Les refus de dimensions ont été observés avec des limites abaissées.
- Une phrase de panne écrite librement dans `technical_description`. Le module ne la retire pas. Il retire seulement une clé JSON inconnue du brouillon structuré.
- L'indexation. Le module n'a pas de client de base. Les cinq comptes ont été relus, sans écriture.

## Validation humaine

Tous les brouillons produits par le test portent `PENDING_HUMAN_VALIDATION` et `requires_human_validation: true`. Aucun humain n'a validé une photographie. Aucun résultat n'est déposé dans `data/partie_2/resultats/`.

## Prérequis pour un premier appel réel au VLM

1. Une photographie non confidentielle, explicitement autorisée, déposée dans `data/partie_2/photos/`. Les figures de `attention.pdf` restent hors de ce répertoire.
2. Une nouvelle mesure de la mémoire et du disque. L'état observé ici, avec Streamlit ouvert, ne laisse pas la place confortable à un modèle visuel de 3,8 milliards de paramètres.
3. Le modèle local déjà présent, `qwen2.5vl:3b`, sans nouveau téléchargement.
4. Une relecture humaine du brouillon avant toute utilisation.
5. Aucune écriture du brouillon dans PGVector ni dans les descriptions validées de la Partie I.

L'Étape II.1 reste au stade du contrôle technique. Le branchement au RAG, le reranking et le fine-tuning ne sont pas commencés.
