# Rapport des tests finaux — Partie I

Date des exécutions : 30 novembre 2026. Machine : macOS arm64, 16 Gio de mémoire, Python 3.11.18. Interpréteur : `.venv/bin/python`. PostgreSQL : conteneur `maintidoc-postgres`, image `pgvector/pgvector:pg16`, état sain. Ollama : version 0.40.16, modèles locaux `qwen2.5:3b` et `qwen2.5vl:3b`.

Aucun modèle n'a été téléchargé. Aucune donnée validée n'a été modifiée. Aucune commande n'a visé un conteneur autre que celui du projet, et celui-ci n'a pas été arrêté.

## Inventaire du dépôt

Modules Python opérationnels :

- lecture et découpage : `read_pdf.py`, `chunk_pdf.py`, `extract_multimodal.py` ;
- index historiques : `index_pdf.py`, `index_tables.py`, `index_images.py`, `index_figure_texts.py`, `index_figure_descriptions.py` ;
- recherches : `search_pdf.py`, `search_tables.py`, `search_images.py`, `search_figure_descriptions.py`, `retrieve_figures.py`, `retrieve_multimodal.py` ;
- preuves : `lire_tableaux.py`, `relations_figures.py`, `reponse_structuree.py`, `filtrer_tables_non_validees.py`, `questions_composites.py` ;
- service : `rag_multimodal.py`, `rag_pdf.py`, `service_maintidoc.py`, `controle_reponse.py`, `consultation_documents.py` ;
- ingestion isolée : `ingestion_texte.py`.

Expérimental :

- `agent_langchain.py` et `outils_agent.py`, agent réel mais non fiable ;
- `describe_figures.py` et `compare_image_retrieval.py`, utilisés pour préparer et comparer les figures, pas dans le classement final.

Incomplet ou hors du parcours de réponse :

- l'index CLIP est peuplé mais n'est pas consulté par la recherche unifiée ;
- l'ingestion d'un nouveau PDF ne valide ni ses tableaux ni ses figures ;
- le dépôt n'est pas un dépôt Git ;
- la validation dans un navigateur graphique n'a pas été exécutée.

Versions relevées dans `.venv` : Streamlit 1.67.0, LlamaIndex Core 0.14.26, embeddings Hugging Face 0.9.0, magasin Postgres 0.10.0, LangChain 1.5.2, LangChain Core 1.8.5, LangGraph 1.2.24, langchain-ollama 1.1.0, PyTorch 2.15.0, Transformers 5.24.1, sentence-transformers 6.3.0, PyMuPDF 2.2, psycopg2-binary 2.9.13, paquet Python Ollama 0.6.3.

## Commandes exécutées et résultats

```bash
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 \
  .venv/bin/python tests/test_interface.py
```

Résultat : code 0, `UNITAIRE_OK pages=11`. Le test couvre le catalogue, le refus d'écraser `attention.pdf`, l'assemblage des questions composites, les citations, le masquage du mot de passe et une connexion Ollama vers un port fermé.

```bash
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 \
  .venv/bin/python tests/test_etat_final.py
```

Résultat : code 0, `ETAT_FINAL_OK`.

- Index avant et après : 25, 24, 3, 3, 7.
- Vecteurs dont le tableau est Table 2 : 0.
- Collection `data_maintidoc_documents_texte` : 0 vecteur au moment de ce contrôle.
- Cellules relues : `O(n^{2} · d)` et `25.8`.
- Composite BLEU + relation de V : `VERIFIEE`, deux parties `VERIFIEE`.
- Question Table 2 : `INSUFFICIENT_EVIDENCE`, sans la valeur 28.4.
- Connexion PostgreSQL réelle vers le port fermé 1 : `OperationalError`, message sans le mot de passe.

```bash
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 \
  .venv/bin/python tests/test_ingestion_texte.py
```

Résultat : code 0, `INGESTION_OK`.

- Index avant et après : 25, 24, 3, 3, 7.
- Fichier texte refusé.
- PDF illisible : `REJETE`, ouverture PyMuPDF impossible.
- PDF sans texte : `REJETE`.
- Interruption après le premier passage : `ECHEC`, 0 vecteur conservé.
- Indexation ensuite : `TEXTE_INDEXE`, 3 passages, dimension 384.
- Second appel : déjà indexé, toujours 3 passages. Réindexation forcée : toujours 3.
- Question sur le code : page 1, `AX-440`, citation vérifiée.
- Même question sur l'autre PDF, température absente et BLEU demandé au mauvais document : « L'information est absente du document sélectionné. »
- Composite complet : `VERIFIEE`. Composite partiel : `PARTIELLE`, avec `VERIFIEE` puis `INSUFFICIENT_EVIDENCE`.
- Nettoyage final : `VECTEURS_COLLECTION 0`.

Contrôle agent, exécuté séparément :

- Question : « What is the serial number of the equipment? »
- Résultat : `ERREUR`, mode `agent`, aucun outil, 3,973 s, avertissement `ECHEC_OUTIL`.
- Index inchangés.

Contrôle d'absence sur l'article, exécuté séparément :

- Question : « Quelle est la température d'huile du compresseur ? »
- Résultat : `INSUFFICIENT_EVIDENCE`, mode `rag`, 5,436 s, aucune citation.
- Phrase obtenue : « La température d'huile du compresseur n'est pas mentionnée dans les passages fournis. L'information est absente des documents. »
- Index inchangés.

Contrôle Streamlit par `AppTest`, sans navigateur graphique :

- pages `Questions`, `Documents`, `Technique` ;
- document par défaut `attention.pdf` ;
- mode Agent présent pour cet article ;
- mode Agent masqué pour un document textuel de test ;
- page Documents : figure `figure_1_page_3`, statut `REVIEW_REQUIRED`, bouton « Indexer le texte », 6 images.
- Résultat : `STREAMLIT_OK`.
- Le fichier de registre utilisé pour ce test a été supprimé ensuite.

Santé HTTP relevée au même moment : `http://127.0.0.1:8501/_stcore/health` a répondu `ok`. Cela confirme que le serveur répond ; cela ne confirme pas le rendu visuel.

## Contrôles de sécurité et de reproductibilité

- Le dossier n'est pas un dépôt Git. Il n'existe donc aucun fichier suivi à inspecter. `.gitignore` exclut `.env`, `.venv/`, les caches, `data/staging/`, `data/documents/`, `data/registre/` et `data/tests-ingestion/`.
- Une recherche du mot de passe dans les sources, la documentation, les JSON et les journaux, en excluant `.env` et `.venv`, n'a rien trouvé. Le secret n'est pas recopié ici.
- Aucun fichier de plus de 20 Mo n'est présent hors de `.venv`. `data/` occupe 1,0 Mo et `data/attention.pdf` occupe 560 Ko.
- Les copies de PDF ajoutés passent par un nom dérivé de leur empreinte, sous `data/documents/`.
- Les tests d'ingestion écrivent puis suppriment uniquement la collection `data_maintidoc_documents_texte`.
- Les versions nécessaires sont figées dans `requirements.txt`. Elles décrivent l'environnement mesuré ; une réinstallation peut résoudre des dépendances transitives légèrement différentes.
- Sauvegarde utile : conserver le volume Docker `maintidoc_pgdata` et le dossier `data/extracted/`. Pour effacer seulement les essais d'ingestion, supprimer les lignes de `data_maintidoc_documents_texte` et les fichiers de `data/documents/`, `data/registre/` et `data/tests-ingestion/`. Ne pas vider les cinq tables historiques.

## Checklist de validation manuelle

La validation visuelle dans un navigateur graphique n'a pas été réalisée : aucun outil de navigateur n'était disponible. `AppTest` et la réponse HTTP `ok` ne la remplacent pas. À faire manuellement sur `http://127.0.0.1:8501` :

- [ ] La page Questions est lisible, avec un document et un mode identifiables.
- [ ] Les trois pages Questions, Documents et Technique sont accessibles.
- [ ] Les trois figures validées s'affichent et restent nettes.
- [ ] Une réponse vérifiée montre le fichier, la page et le statut de la citation.
- [ ] Table 2 est visible avec le statut `REVIEW_REQUIRED`.
- [ ] Le dépôt d'un petit PDF synthétique ne remplace pas `attention.pdf`.
- [ ] Le bouton d'indexation fait passer ce PDF à `TEXTE_INDEXE`.
- [ ] Le sélecteur permet de passer de l'article au nouveau PDF.
- [ ] Une question sur l'article et une question sur le nouveau PDF affichent des sources différentes.
- [ ] Le mode Agent est proposé pour l'article et masqué pour le nouveau PDF.
- [ ] Une erreur Ollama ou PostgreSQL, si elle est provoquée, s'affiche sans mot de passe.

## Inventaire des livrables

| Fichier | Contenu |
| --- | --- |
| `README.md` | présentation, installation, modes, tests et limites |
| `requirements.txt` | versions Python mesurées |
| `docs/note_technique_partie_1.md` | fonctionnement et mesures |
| `docs/demo_partie_1.md` | scénario de 6 à 8 minutes |
| `docs/rapport_tests_partie_1.md` | commandes, résultats, sécurité et checklist |
| `tests/test_etat_final.py` | contrôle relisible des index et des preuves |

Les fichiers validés de `data/extracted/`, `data/attention.pdf` et les cinq index historiques font partie de l'état démontrable. Ils n'ont pas été régénérés.

## Point qui empêche de déclarer la livraison close

La démonstration peut être préparée, les tests automatiques passent et les index sont conformes. Deux points restent ouverts : le projet n'a pas d'historique Git, donc la reproductibilité distante n'est pas encore assurée, et le parcours visuel du navigateur n'a pas été exécuté. La Partie I n'est pas déclarée terminée tant que cette checklist n'a pas été cochée par une personne devant l'interface.
