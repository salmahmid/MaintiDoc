# Plan de conformité — corpus de maintenance

Date de l'audit : 3 décembre 2026. Ce document est un audit. Aucun modèle, aucun PDF et aucun paquet n'ont été téléchargés. Aucune base n'a été modifiée. Les comptes d'index sont des lectures `SELECT COUNT` dans une transaction en lecture seule.

La feuille de route originale du Pr. Mohamed Youssfi n'est pas dans le dépôt. Elle n'apparaît pas non plus aux deux premiers niveaux de `Desktop`, `Documents` ou `Downloads`. Le tableau des écarts compare donc le code réel aux exigences écrites dans la mission du 3 décembre 2026. Ce ne sont pas des citations d'un PDF de cours. Si le document original diffère, ce plan devra être révisé avant toute implémentation.

L'Étape 1 du professeur, telle que formulée dans cette mission, demande :

1. 30 à 50 documents autorisés, couvrant deux familles d'équipements.
2. Une extraction PDF avec PyMuPDF, et un OCR local lorsque le texte n'est pas extractible.
3. Des métadonnées d'équipement, de version, de page, de provenance et de droits d'accès.
4. Des embeddings BGE-M3 et une indexation Qdrant.
5. Une chaîne RAG LangChain, une API FastAPI et une interface Streamlit.
6. Pour l'étape suivante seulement : photographies d'équipements, VLM, recherche texte-image et reranking.

## 1. Tableau des écarts

| Exigence de l'Étape 1 | État | Constat au 3 décembre 2026 | Dépendance |
| --- | --- | --- | --- |
| 30 à 50 documents autorisés, deux familles | Absent | Aucun manuel de maintenance. Un article scientifique et quatre PDF de test synthétiques | Documents et autorisations externes |
| Extraction PyMuPDF | Fonctionnel pour un texte déjà présent | PyMuPDF 2.2 lit `attention.pdf` (11 pages) et les PDF de test | Déjà installé |
| OCR local si nécessaire | Absent | Ni Tesseract, ni `pytesseract`, ni `easyocr`. Un PDF sans texte est rejeté | Outil OCR déjà sur la machine, ou décision d'installation |
| Métadonnées équipement, version, provenance, droits | Absent | La page et le nom de fichier sont conservés. Le registre d'ingestion ne porte ni famille, ni licence, ni droit | Schéma de registre, puis documents réels |
| Embeddings BGE-M3 | Absent | Le modèle chargé est `intfloat/multilingual-e5-small`, 384 dimensions. BGE-M3 n'est pas dans le cache Hugging Face | Espace disque, puis poids du modèle |
| Indexation Qdrant | Absent | Le magasin est PostgreSQL 16 / PGVector, conteneur `maintidoc-postgres`. `qdrant_client` n'est pas installé | Image ou bibliothèque séparée, sans toucher au volume existant |
| Chaîne RAG LangChain | Partiel | Le RAG fiable passe par LlamaIndex et un contrôleur. LangChain sert à l'agent expérimental, pas à la chaîne documentaire principale | Conserver le RAG actuel ; ajouter une chaîne à côté |
| API FastAPI | Absent | `fastapi` n'est pas installé. Le service Python est appelé par Streamlit | Petit ajout logiciel, après un corpus réel |
| Interface Streamlit | Fonctionnel | `app.py`, Streamlit 1.67.0, pages Questions, Documents et Technique | À conserver |
| Étape suivante : photos, VLM, texte-image, reranking | Partiel et non validé | Le module photo existe et ses tests techniques passent. Aucune photo autorisée. CLIP est indexé mais absent du classement. Aucun reranker | Hors de l'Étape 1 ; ne pas le démarrer avant le corpus |

Ce qui reste fonctionnel et ne doit pas être repris :

- RAG contrôlé sur `attention.pdf`, avec citations et refus quand la preuve manque.
- Tableaux 1 et 3 validés. Table 2 en `REVIEW_REQUIRED`, avec 0 vecteur de tableau.
- Trois figures validées.
- Agent LangChain expérimental, séparé du mode RAG.
- Ingestion textuelle isolée, collection `data_maintidoc_documents_texte`.
- Module `src/analyser_photo_equipement.py`, contrôlé par `tests/test_analyse_photo.py`.

Index relus le 3 décembre 2026, sans écriture :

| Table | Vecteurs |
| --- | ---: |
| `data_chunks` | 25 |
| `data_maintidoc_table_embeddings` | 24 |
| `data_maintidoc_image_embeddings` | 3 |
| `data_maintidoc_figure_text_embeddings` | 3 |
| `data_maintidoc_figure_description_embeddings` | 7 |
| `data_maintidoc_documents_texte` | 0 |
| vecteurs dont `table_id` commence par `table_2` | 0 |

## 2. Inventaire des données réellement disponibles

Aucun fichier du dépôt n'est un manuel de maintenance autorisé. Aucune autorisation d'indexation n'est enregistrée.

| Fichier | Nature | Taille | Pages | Autorisation connue |
| --- | --- | ---: | ---: | --- |
| `data/attention.pdf` | Article scientifique *Attention Is All You Need*, auteurs portés par les métadonnées PDF | 569 417 octets | 11 | Document expérimental de la Partie I. Pas un manuel. Aucune fiche de droit de maintenance |
| `data/tests-ingestion/pompe.pdf` | Texte synthétique créé par `tests/test_ingestion_texte.py` | 1 699 octets | 3 | Aucune. Phrases de test : pompe P-17, code AX-440 |
| `data/tests-ingestion/ventilateur.pdf` | Texte synthétique du même test | 890 octets | 1 | Aucune. Phrase de test : ventilateur V-8, code BR-220 |
| `data/tests-ingestion/vide.pdf` | Page blanche créée par le test | 518 octets | 1 | Aucune. Rejet attendu : texte insuffisant |
| `data/tests-ingestion/faux.pdf` | Octets qui ne forment pas un PDF exploitable | 57 octets | — | Aucune. Rejet attendu |
| Copies sous `data/tests-ingestion/documents/` | Empreintes SHA-256 des quatre fichiers ci-dessus | — | — | Aucune |
| `data/tests-ingestion/registre.json` | Journal de ce test d'ingestion | — | — | Ce n'est pas un registre d'autorisation. Deux fiches y portent encore `TEXTE_INDEXE`, alors que la collection compte aujourd'hui 0 vecteur |
| `data/extracted/` | Figures, tableaux et JSON de l'article | 444 Ko | — | Validations du 30 novembre 2026 pour l'article seulement |
| `data/partie_2/photos/` | Avertissement seul | — | — | Aucune photographie déposée |
| `data/documents/` | Absent | — | — | Aucun PDF déposé par l'interface |
| `data/registre/documents.json` | Absent | — | — | Le chemin prévu par `ingestion_texte.py` n'a pas de fichier |

`data/staging/` existe et ne contient aucun PDF. Les figures PNG de l'article restent des schémas scientifiques. Le module photo refuse de les traiter comme des photographies d'équipement tant qu'elles sont hors de `data/partie_2/photos/`.

Les phrases de la pompe et du ventilateur servent à vérifier qu'une question sur un document ne rapporte pas le code de l'autre. Elles ne deviennent pas, par ce plan, des notices autorisées.

## 3. Dépendances et obstacles

Versions présentes dans `.venv` et utiles à cet audit : Python 3.11, Streamlit 1.67.0, LlamaIndex Core 0.14.26, LangChain 1.5.2, LangGraph 1.2.24, PyMuPDF 2.2, PyTorch 2.15.0, Transformers 5.24.1, sentence-transformers 6.3.0. Le dossier `.venv` occupe 1,8 Gio.

Paquets absents : `fastapi`, `qdrant_client`, `FlagEmbedding`, `pytesseract`, `easyocr`. La commande `tesseract` est absente du chemin.

Cache Hugging Face, 1,7 Gio, modèles présents :

- `intfloat/multilingual-e5-small`, utilisé ;
- `openai/clip-vit-base-patch32`, utilisé par l'index image ;
- `laion/CLIP-ViT-B-32-laion2B-s34B-b79K`, présent dans le cache, non chargé par le code.

Ollama : dossier de modèles 4,8 Gio, avec `qwen2.5` et `qwen2.5vl` seulement. Ce plan ne charge pas le VLM.

Machine mesurée pendant l'audit :

| Ressource | Mesure |
| --- | --- |
| Processeur | 10 cœurs |
| Mémoire physique | 16 Gio, soit `17179869184` octets |
| Pages libres | 4 153, soit environ 65 Mio |
| Pages du compresseur | 404 296 |
| Échanges disque cumulés | 6 320 218 entrées, 7 850 091 sorties |
| Disque de données | 228 Gio, 179 Gio utilisés, 3,0 Gio disponibles, 99 % |

Le disque est l'obstacle immédiat. Trois Gio libres ne laissent pas la place à un modèle d'environ 2 Gio, à son cache et à une nouvelle base, tout en gardant le système utilisable. La mémoire libre affichée est trop basse pour charger un encodeur supplémentaire à côté de Streamlit, de PostgreSQL et d'Ollama.

Taille publique rappelée, non mesurée ici : les poids de `BAAI/bge-m3` sont de l'ordre de 2 Gio et produisent des vecteurs denses de 1 024 dimensions. Ce chiffre sert à décider s'il y a de la place. Il ne remplace pas une mesure locale, et le fichier n'a pas été téléchargé.

Autres obstacles :

- Les cinq index sont en 384 dimensions. Leurs vecteurs E5 ne peuvent pas être recopiés dans une collection BGE-M3.
- Le registre de test est périmé par rapport à la collection vide. Un futur registre devra être relu contre la base, pas copié depuis `registre.json`.
- L'ingestion actuelle limite un PDF à 20 Mio, 40 pages et 120 fragments. Un corpus de 30 à 50 manuels dépassera ces garde-fous. Les relever est une décision à part, après autorisation.
- Table 2 et les descriptions non validées ne doivent pas entrer dans le nouveau corpus.

## 4. Familles proposées

Deux familles suffisent pour la cible de 30 à 50 documents, et elles correspondent aux noms déjà utilisés par les tests d'isolation :

1. Pompes centrifuges : notices, vues éclatées, couples de serrage, paliers, garnitures, plaques signalétiques.
2. Ventilateurs industriels : notices, roulements, courroies ou accouplements, équilibrage, plaques signalétiques.

Ce choix permet de réutiliser le critère déjà codé : une question sur la pompe P-17 ne doit pas retourner le code du ventilateur V-8, et l'inverse. Les futurs documents réels recevront leurs propres identifiants. Les codes AX-440 et BR-220 restent des codes de test.

Ces familles ne sont pas approvisionnées. Le plan n'en crée aucun document.

## 5. Registre documentaire cible

Le registre opérationnel actuel, quand il existe, est `data/registre/documents.json`. Il contient l'identifiant SHA-256, le nom, le chemin, les pages, l'état d'ingestion et la collection. Il ne contient pas les droits.

Le registre de conformité reste un fichier distinct, à créer seulement quand un document réel est déposé. Nom prévu : `data/registre/corpus_maintenance.json`. Il n'est pas créé par cet audit. Aucune fiche n'est préremplie.

Champs d'une fiche :

| Champ | Contenu |
| --- | --- |
| `identifiant` | SHA-256 des octets du fichier |
| `famille` | `pompes_centrifuges` ou `ventilateurs_industriels` |
| `equipement` | Nom de l'équipement couvert par le document |
| `fabricant` | Nom lu sur la source, vide si absent |
| `modele` | Référence lue sur la source, vide si absente |
| `version` | Révision ou édition du document |
| `source` | URL, fournisseur ou support d'origine |
| `licence` | Licence ou contrat indiqué par la source |
| `langue` | `fr`, `en` ou autre code |
| `pages` | Nombre de pages lu par PyMuPDF |
| `statut_autorisation` | `en_attente`, `autorise_indexation`, `refuse` ou `expire` |
| `droits_acces` | Qui peut lire, interroger et citer le document |
| `date_decision` | Date de la décision humaine |
| `empreinte_decision` | Identifiant de la personne ou du document d'autorisation, sans inventer l'un ni l'autre |

Règles :

- `autorise_indexation` est la seule valeur qui ouvre l'indexation.
- Une fiche sans `licence` et sans `droits_acces` reste `en_attente`.
- `attention.pdf` et les PDF synthétiques n'entrent pas dans ce registre.
- Le registre ne copie pas les JSON validés de la Partie I.

## 6. Options techniques sans détruire PGVector

### BGE-M3

Le charger plus tard avec `sentence-transformers`, déjà installé, dans une nouvelle collection. Ne pas remplacer `creer_modele()` ni réécrire `data_chunks`.

Condition préalable : au moins 8 Gio libres immédiatement avant le téléchargement. Le disque en a 3,0 aujourd'hui, donc le téléchargement est refusé. Après le téléchargement, mesurer la RAM au repos puis pendant un seul encodage, avec Streamlit et Ollama dans l'état où ils seront utilisés. Si les pages libres restent de l'ordre de quelques dizaines de Mio, l'encodage se fait document par document, puis le processus est fermé.

### Qdrant

Trois options, toutes hors du volume `maintidoc_pgdata` :

| Option | Effet sur les index actuels | Coût sur cette machine | Place dans le plan |
| --- | --- | --- | --- |
| Conteneur Qdrant séparé, volume Docker propre | Nul si le conteneur `maintidoc-postgres` n'est ni recréé ni supprimé | Une image et un volume, à refuser avec 3 Gio libres | Cible demandée, après libération du disque |
| Qdrant embarqué, dossier `data/qdrant/` | Nul | Pas d'image Docker, mais les segments occupent le même disque | Repli possible si l'image Docker ne passe pas |
| Nouvelle table PGVector en 1 024 dimensions | Nul pour les cinq tables si le nom est nouveau | Pas de seconde base ; s'éloigne de la demande Qdrant | Banc temporaire seulement, nommé comme tel |

La bascule consiste à écrire les nouveaux vecteurs à côté des anciens, comparer les réponses, puis décider. Elle ne consiste pas à vider `data_chunks`.

### FastAPI

Ajouter `fastapi` et `uvicorn` devant `Service.executer`, sans retirer Streamlit et sans dupliquer le contrôleur. Le paquet est petit, mais il n'apporte rien tant que le corpus autorisé est vide. L'API exposera le statut de citation déjà produit par le service. Elle ne devient pas un second RAG.

La chaîne LangChain de l'Étape 1, lorsqu'elle sera écrite, interroge la collection Qdrant du corpus de maintenance. Elle ne remplace pas le parcours LlamaIndex de `attention.pdf`. L'agent expérimental reste sur l'article.

### OCR

PyMuPDF reste le premier lecteur. L'OCR ne démarre que sur une page dont le texte extractible est vide ou trop court. Tesseract n'est pas installé. Aucun modèle d'OCR ne sera téléchargé dans l'état actuel du disque. La première piste à évaluer, sans téléchargement, est le cadre Vision déjà fourni par macOS. Un essai sur un document autorisé devra montrer le texte lu, la page et les mots incertains. Un PDF synthétique vide ne sert pas de preuve d'OCR.

## 7. Architecture cible

```text
Documents autorisés
  data/registre/corpus_maintenance.json
  PyMuPDF, puis OCR local seulement si la page n'a pas de texte
        |
        +-- Partie I, inchangée
        |     attention.pdf
        |     E5, 384 dimensions
        |     cinq tables PGVector + collection texte isolée
        |     RAG contrôlé LlamaIndex, agent LangChain expérimental
        |     Streamlit
        |
        +-- Étape 1, magasins nouveaux
              BGE-M3, 1 024 dimensions
              Qdrant, volume séparé
              métadonnées de famille, version, page, provenance et droits
              chaîne LangChain limitée à ce corpus
              FastAPI sur le service existant
              Streamlit conservé

Étape suivante, déjà préparée mais non alimentée
  data/partie_2/photos/
  qwen2.5vl:3b, brouillon PENDING_HUMAN_VALIDATION
  recherche texte-image et reranking : non commencés
```

## 8. Plan d'action

Chaque sous-étape s'arrête si son critère échoue. Aucune ne télécharge un modèle tant que le disque n'a pas 8 Gio libres.

| Ordre | Sous-étape | Critère de validation | Test |
| --- | --- | --- | --- |
| 1 | Recevoir la feuille de route originale et 30 à 50 documents autorisés, répartis sur les deux familles | Chaque fichier a une fiche `autorise_indexation`, une licence et des droits. Les deux familles sont représentées. Le total est compris entre 30 et 50 | Lecture du registre : toute fiche incomplète reste `en_attente` et n'est pas indexée |
| 2 | Écrire le registre sans indexer | Le fichier ne contient que des documents déposés. `attention.pdf` et les PDF synthétiques en sont absents | Test unitaire : fiche incomplète refusée ; empreinte SHA-256 stable |
| 3 | Extraire avec PyMuPDF | Page, texte et nombre de pages enregistrés pour chaque document autorisé | Relecture d'une page connue ; un PDF illisible est rejeté sans écriture Qdrant |
| 4 | Décider l'OCR sur une page sans texte | Le texte OCR est marqué comme OCR, avec la page et les incertitudes | Une page déjà textuelle ne passe pas par l'OCR. Aucun essai tant qu'un document scanné autorisé manque |
| 5 | Mesurer le disque et la RAM | Au moins 8 Gio libres avant un téléchargement. La mémoire est relevée avant et après un encodage | Le test refuse de continuer si l'espace est inférieur au seuil. Il ne télécharge rien lui-même |
| 6 | Encoder avec BGE-M3 dans une collection nouvelle | Les cinq tables historiques restent à 25, 24, 3, 3 et 7. La collection texte historique reste à 0 tant qu'aucun nouveau dépôt ne la vise | Comptage avant et après. Un vecteur de contrôle a 1 024 dimensions |
| 7 | Créer Qdrant à côté | Le volume `maintidoc_pgdata` n'est ni supprimé ni réinitialisé. Les charges portent l'identifiant, la page, la famille et le droit | Une recherche filtrée sur une famille ne renvoie pas l'autre |
| 8 | Chaîne LangChain du corpus, puis FastAPI | La réponse cite le document, la page et l'identifiant. Une question sur l'article continue d'emprunter l'ancien RAG | Question de pompe et question de ventilateur sur des documents réels ; l'ancien test `ANALYSE_PHOTO_OK` et les tests de l'article restent verts |
| 9 | Seulement ensuite : photo autorisée, VLM, recherche texte-image, reranking | Un brouillon photo reste `PENDING_HUMAN_VALIDATION`. Aucune description n'entre dans Qdrant sans validation | Déjà défini pour le module photo. Non exécuté dans cette étape |

## 9. Points qui exigent un apport externe

- La feuille de route originale, pour confirmer que cette mission en reprend bien toutes les exigences.
- 30 à 50 documents de maintenance, avec la licence et le droit d'indexation de chacun.
- Une décision humaine pour chaque fiche : `autorise_indexation`, `refuse` ou `expire`.
- Au moins un document par famille. Une seule famille ne répond pas à la demande.
- Si des pages sont scannées, un document scanné autorisé pour juger l'OCR.
- De l'espace disque libéré par l'utilisateur avant BGE-M3 et Qdrant. Cet audit n'efface aucun fichier.
- Pour l'étape suivante, une photographie d'équipement non confidentielle et explicitement autorisée.

Sans ces éléments, l'implémentation de BGE-M3, de Qdrant ou de FastAPI ne rendrait pas le prototype conforme. Elle ajouterait une base vide à côté d'un article scientifique.
