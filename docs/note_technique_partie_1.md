# Note technique — Partie I

Cette note décrit l'état réel de MaintiDoc après les contrôles du 30 novembre 2026. Les chiffres proviennent des commandes indiquées dans `docs/rapport_tests_partie_1.md`. Ils concernent `data/attention.pdf` et les PDF synthétiques créés pour les tests. Ils ne caractérisent pas un corpus plus large.

## Extraction du PDF

`src/read_pdf.py` lit `data/attention.pdf` avec LlamaIndex et PyMuPDF, à raison d'un document par page. Le catalogue de l'interface compte 11 pages. L'extraction multimodale conserve les images dans `data/extracted/images/` et les tableaux dans `data/extracted/tables/`.

Le manifeste `data/extracted/manifest.json` relie les pages, les figures et les tableaux. Trois figures sont validées : `figure_1_page_3`, `figure_2_left_page_4` et `figure_2_right_page_4`.

## Découpage et validation des tailles

`src/chunk_pdf.py` utilise `SentenceSplitter` avec une taille de 448 tokens et un recouvrement de 50. `src/index_pdf.py` recalcule la longueur vue par E5, préfixe et tokens spéciaux compris, et s'arrête si un passage dépasse 512 tokens. L'index textuel historique contient 25 vecteurs.

Ces constantes n'ont pas été modifiées pour la livraison.

## Embeddings textuels E5

Le modèle est `intfloat/multilingual-e5-small`, en 384 dimensions, sur CPU, avec des vecteurs normalisés. Les passages reçoivent le préfixe `passage: ` et les questions le préfixe `query: `. Le même modèle sert au texte, aux cellules de tableaux, aux légendes, aux descriptions et à la collection des nouveaux PDF.

Pendant les tests, Hugging Face était hors ligne. Le chargeur a utilisé le commit déjà présent dans le cache local.

## PostgreSQL et PGVector

Le conteneur `maintidoc-postgres` utilise l'image `pgvector/pgvector:pg16`. Au moment du contrôle, il était démarré et sain depuis quatre jours. L'extension `vector` est créée par `docker/init-vector.sql`. Les identifiants restent dans `.env`, lu par `charger_environnement()` sans être affiché. `message_sans_secret()` remplace le mot de passe par `***` dans les messages d'erreur.

Les tables historiques et leurs volumes mesurés sont :

| Table physique | Vecteurs |
| --- | ---: |
| `data_chunks` | 25 |
| `data_maintidoc_table_embeddings` | 24 |
| `data_maintidoc_image_embeddings` | 3 |
| `data_maintidoc_figure_text_embeddings` | 3 |
| `data_maintidoc_figure_description_embeddings` | 7 |

La collection textuelle des nouveaux documents est `data_maintidoc_documents_texte`. Après le test d'ingestion et son nettoyage, elle contenait 0 vecteur. Les index historiques n'ont pas d'index HNSW.

LlamaIndex remplace la métadonnée `document_id` par son propre identifiant lors d'une insertion. L'ingestion conserve donc l'empreinte SHA-256 dans `maintidoc_id`, puis rétablit `document_id` par une mise à jour SQL. Les recherches filtrent sur cette empreinte.

## Extraction des images et des tableaux

Les tableaux validés sont Table 1, page 6, et Table 3, page 9. Leurs cellules sont dans `data/extracted/tables/validated/`. Table 2, page 8, a le statut `REVIEW_REQUIRED`. Le contrôle SQL du 30 novembre compte 0 vecteur dont `table_id` commence par `table_2`. Sa grille brute n'est pas une source de fait, et les fragments textuels qui reproduisent cette grille sont filtrés. Le reste de la page 8 peut encore contenir des valeurs dans la prose : elles ne deviennent pas pour autant des faits de Table 2.

Les valeurs validées utilisées par les réponses structurées comprennent notamment :

- Table 1, self-attention : complexité par couche `O(n^{2} · d)`, opérations séquentielles `O(1)`, longueur de chemin `O(1)` ;
- Table 3, ligne de base : N=6, d_model=512, d_ff=2048, h=8, d_k=64, d_v=64, P_drop=0.1, ε_ls=0.1, 100K steps, PPL 4.92, BLEU 25.8, 65 millions de paramètres.

Une cellule vide reste vide. Une valeur héritée de la ligne de base est marquée comme héritée.

## CLIP et ses limites observées

`src/index_images.py` a produit trois vecteurs CLIP de 512 dimensions, un par figure validée. Le script de comparaison `src/compare_image_retrieval.py` a montré que ce classement visuel était moins fiable que la recherche textuelle sur les légendes pour retrouver la figure demandée. `src/retrieve_multimodal.py` ne consulte pas cet index. Les trois vecteurs sont conservés, sans servir au choix de la source.

## Descriptions VLM et validation humaine

`src/describe_figures.py` peut demander à `qwen2.5vl:3b` un brouillon de description. Les descriptions retenues sont les fichiers validés de `data/extracted/figures/descriptions_validated/`. La génération n'est pas relancée au moment d'une question. Sept vecteurs de descriptions et trois vecteurs de légendes sont interrogeables.

Pour la figure 2 gauche, la relation validée indique que V rejoint le MatMul supérieur par une branche séparée. V ne rejoint pas SoftMax. La formule textuelle du PDF et le dessin restent deux sources distinctes.

## RAG multimodal et recherche hiérarchique

`src/rag_multimodal.py` traite d'abord les demandes séparables. Pour chaque demande, une cellule unique ou une relation de figure validée répond sans passer par le modèle. Sinon, la recherche consulte les descriptions, les légendes, les tableaux validés, puis le texte, dans la limite du budget de prompt.

Le budget tient compte d'une fenêtre Ollama de 4096 tokens et réserve 400 tokens à la réponse. Le modèle de génération est `qwen2.5:3b`, servi sur `http://127.0.0.1:11434`.

## Extraction déterministe des faits

`src/lire_tableaux.py` ne retourne une cellule unique que si une seule ligne et une seule colonne correspondent. `src/relations_figures.py` lit les relations du JSON validé. `src/reponse_structuree.py` donne la priorité à la cellule sur la relation, ce qui évite d'appliquer une relation de figure à une question de tableau.

Le contrôle du 30 novembre a relu, sans nouvel appel au modèle, la complexité `O(n^{2} · d)` et le BLEU `25.8`.

## Vérification des citations

Une citation est `verifiee` lorsque le passage cité contient l'extrait validé, ou lorsque la colonne nommée et la valeur exacte sont confirmées. Un simple recouvrement de mots est `non verifiable` et ne suffit jamais. Une citation manquante n'est pas inventée.

Pour un PDF ajouté, la citation `verifiee` signifie que la réponse recopie un passage du document et de la page sélectionnés. Elle ne valide ni un tableau ni une figure de ce PDF.

## Questions composites

`src/questions_composites.py` sépare une question seulement si chaque partie contient une interrogation reconnaissable. Les parties sont ensuite vérifiées indépendamment.

- Toutes vérifiées : `VERIFIEE`.
- Une partie vérifiée seulement : `PARTIELLE`.
- Aucune vérifiée : le statut de la preuve restante, souvent `INSUFFICIENT_EVIDENCE`.
- Découpage incertain : l'avertissement `DECOMPOSITION_INCERTAINE` est ajouté et un statut qui aurait été `VERIFIEE` est abaissé à `PARTIELLE`.

La question « Quel est le BLEU du modèle base et comment V rejoint-il le MatMul supérieur ? » a donné, le 30 novembre, `VERIFIEE` pour les deux parties.

## LangChain et limites de Qwen2.5:3b

`src/agent_langchain.py` construit un agent avec `create_agent`, `ChatOllama` et cinq outils : cellule de tableau, relations de figure, recherche de tableaux, recherche de figures et recherche de texte. La température est 0, la fenêtre 4096 et la prévision 400 tokens. Le nombre d'appels du modèle est limité à 6.

Les descriptions d'outils sont courtes : des descriptions longues ont déjà produit des générations vides. Le modèle ignore aussi un choix d'outil forcé. Il peut répondre de mémoire, n'appeler aucun outil, en choisir un autre que celui qui porte le fait, ou inventer un argument.

Contrôle exécuté le 30 novembre : la question « What is the serial number of the equipment ? » en mode agent a retourné `ERREUR`, avec l'avertissement `ECHEC_OUTIL`, aucun outil appelé, en 3,973 s. La réponse affichée est : « Échec de l'agent : aucun outil n'a été appelé. Aucun fait n'est établi. » Les cinq index sont restés inchangés. Ce résultat n'est pas présenté comme un succès du RAG.

Le contrôleur de `src/controle_reponse.py` s'applique après l'agent. Il peut remplacer une réponse non prouvée par une phrase sûre. Il ne lance le RAG à la place de l'agent que si le repli est demandé explicitement. L'interface ne le demande pas.

## Interface Streamlit

`app.py` affiche trois pages : Questions, Documents et Technique. Le sélecteur de document vaut `attention.pdf` par défaut. Le choix Agent n'apparaît que pour ce document. Les figures validées sont affichées, et Table 2 est montrée avec son statut `REVIEW_REQUIRED`.

Le test `AppTest` du 30 novembre a confirmé les trois pages, le document par défaut, six éléments image, le masquage de l'agent pour un document textuel fictif et la présence du bouton d'indexation. Ce test ne remplace pas une vérification dans un navigateur graphique, qui n'a pas été faite.

## Ingestion textuelle des nouveaux PDF

`src/ingestion_texte.py` accepte un PDF, refuse un autre type, refuse un PDF illisible et refuse une page sans texte exploitable. Les limites sont 20 Mo, 40 pages et 120 passages. Un échec en cours d'indexation supprime les vecteurs du document et ne le rend pas interrogeable. Une seconde demande sans forçage ne réécrit pas les vecteurs.

Le test a indexé un PDF synthétique de trois passages, dimension 384, puis a posé une question dont la réponse recopiait le code `AX-440` à la page 1. La même question sur un autre PDF synthétique a répondu que l'information était absente. Une question sur le BLEU, posée au PDF de la pompe, a également été refusée : les faits de l'article ne sont pas réutilisés.

Les vecteurs de test ont été supprimés. La collection comptait 0 vecteur à la fin.

## Résultats expérimentaux mesurés

Mesures relues ou rejouées le 30 novembre 2026 :

| Contrôle | Résultat |
| --- | --- |
| Cinq index historiques, avant et après les tests | 25, 24, 3, 3, 7 |
| Vecteurs Table 2 | 0 |
| Collection multi-documents après nettoyage | 0 |
| Complexité self-attention | `O(n^{2} · d)`, cellule unique |
| BLEU du modèle de base | `25.8`, cellule unique |
| Question composite BLEU + relation de V | `VERIFIEE`, deux parties `VERIFIEE` |
| BLEU demandé pour Table 2 | `INSUFFICIENT_EVIDENCE`, valeur 28.4 absente |
| Température d'huile, mode RAG | `INSUFFICIENT_EVIDENCE`, 5,436 s, aucune citation |
| Agent sans outil sur un numéro de série | `ERREUR`, 3,973 s |
| Ingestion synthétique | 3 vecteurs, puis refus croisés, puis suppression |

La température d'huile a produit la phrase : « La température d'huile du compresseur n'est pas mentionnée dans les passages fournis. L'information est absente des documents. »

## Limites méthodologiques

Toutes les preuves structurées viennent d'un seul article et d'une validation humaine. Un bon résultat sur cet article ne mesure pas la qualité du système sur un manuel, un rapport ou un autre PDF. Les PDF ajoutés n'ont pas de faits structurés : une citation textuelle exacte peut quand même reproduire une phrase ambiguë ou incomplète.

Les comparaisons CLIP et les échecs de l'agent sont des observations de cette configuration, avec `qwen2.5:3b` et des descriptions d'outils courtes. Un autre modèle ou un autre corpus demanderait une nouvelle mesure. Aucune exactitude globale n'est calculée à partir de ces quelques questions.
