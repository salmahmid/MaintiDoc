# Étude d'initialisation — Étape 2

Date de l'audit : 1er décembre 2026. Cette étude est en lecture seule. Aucun modèle n'a été téléchargé, aucun entraînement n'a été lancé, aucune photographie n'a été soumise au VLM, et aucun index n'a été modifié.

L'Étape 2 n'est pas validée. Les chiffres mesurés sur `attention.pdf` ne sont pas des résultats sur des photographies d'équipements.

## 1. État réel de MaintiDoc

Référence Git : branche `main`, commit `5c86fbbfbd0d118e9573e978d093b0b0c23f6bce`. Au moment de l'audit, ce commit est bien `HEAD`. Le répertoire de travail contient des fichiers non suivis, absents de cette référence : les documents de soutenance, le PowerPoint, et la présente étude. Aucun script suivi n'est modifié.

### Réutilisable pour l'Étape 2

| Bloc | Modules | Ce qu'il fait déjà |
| --- | --- | --- |
| Lecture PDF | `read_pdf.py`, `extract_multimodal.py`, `chunk_pdf.py` | 11 pages, images et tableaux extraits, découpage 448 / 50 |
| E5 | `reglages.py` | `intfloat/multilingual-e5-small`, 384 dimensions, préfixes `passage:` et `query:`, CPU |
| CLIP | `index_images.py`, `search_images.py`, `compare_image_retrieval.py` | `openai/clip-vit-base-patch32`, 512 dimensions, 3 figures de l'article |
| VLM | `describe_figures.py` | `qwen2.5vl:3b` produit un brouillon JSON, statut `PENDING_HUMAN_VALIDATION` |
| Index | cinq magasins PGVector | volumes relus le 1er décembre : 25, 24, 3, 3 et 7 |
| RAG contrôlé | `rag_multimodal.py`, `lire_tableaux.py`, `relations_figures.py`, `reponse_structuree.py` | cellule ou relation d'abord, sinon recherche hiérarchique, puis Qwen2.5:3b |
| Citations | `controle_reponse.py`, `rag_multimodal.py` | une citation n'est `verifiee` que si l'extrait validé est présent |
| Service | `service_maintidoc.py` | `executer(question, mode="rag"\|"agent")`, repli désactivé |
| Agent | `agent_langchain.py`, `outils_agent.py` | cinq outils, expérimental, non fiable |
| Interface | `app.py` | Questions, Documents, Technique. L'agent est masqué hors de l'article |
| Ingestion | `ingestion_texte.py` | texte seul, collection `data_maintidoc_documents_texte` |
| Tests | `tests/test_interface.py`, `test_etat_final.py`, `test_formulations_tableaux.py`, `test_ingestion_texte.py` | article, formulations, isolation, ingestion synthétique |

### Non réutilisable tel quel

- CLIP n'est pas branché dans `retrieve_multimodal.py`. Le classement utilise les légendes et les descriptions textuelles.
- Le VLM ne reçoit que les trois PNG de figures de l'article. Il n'existe pas de chemin « photographie d'équipement ».
- Les descriptions retenues sont les JSON validés à la main. Le brouillon du VLM n'est pas une preuve.
- L'ingestion d'un nouveau PDF n'extrait ni n'indexe ses tableaux et ses figures comme faits validés.
- Aucun reranker, aucun jeu d'exemples question-passage, aucune métrique nDCG ou MRR n'existe dans le code.
- Table 2 reste `REVIEW_REQUIRED`, avec 0 vecteur dans l'index des tableaux.
- La collection multi-documents a été relue à 0 vecteur.

Index relus, sans écriture :

| Table | Vecteurs |
| --- | ---: |
| `data_chunks` | 25 |
| `data_maintidoc_table_embeddings` | 24 |
| `data_maintidoc_image_embeddings` | 3 |
| `data_maintidoc_figure_text_embeddings` | 3 |
| `data_maintidoc_figure_description_embeddings` | 7 |
| `data_maintidoc_documents_texte` | 0 |

Dépendances figées dans `requirements.txt` : Python du `.venv` 3.11, Streamlit 1.67.0, LlamaIndex Core 0.14.26, LangChain 1.5.2, LangGraph 1.2.24, PyTorch 2.15.0, Transformers 5.24.1, sentence-transformers 6.3.0. `sentence-transformers` est installé, mais aucun `CrossEncoder` n'est appelé.

Le cache Hugging Face contient aussi `laion/CLIP-ViT-B-32-laion2B-s34B-b79K`. Le code charge `openai/clip-vit-base-patch32`. Le modèle LAION n'est pas un composant de MaintiDoc.

## 2. Exigences de l'Étape 2

La feuille de route originale du professeur Mohamed Youssfi n'a pas été trouvée dans le dépôt, ni dans `Documents`, `Downloads` ou le premier niveau du Bureau, sous les noms cherchés. Les exigences ci-dessous sont celles de la mission d'audit du 1er décembre 2026. Elles ne sont pas une citation d'un PDF de cours.

Exigences retenues pour l'Étape 2 :

1. Analyser une photographie d'équipement avec un VLM, sans traiter de cliché confidentiel.
2. Connaître les limites de lecture des étiquettes, voyants et schémas.
3. Constituer 800 à 1 500 exemples vérifiés : question, passage candidat, pertinence, provenance.
4. Séparer entraînement, validation et test sans fuite entre documents ou équipements.
5. Comparer une recherche sans reranker, un reranker multilingue léger, et une adaptation locale éventuelle.
6. Mesurer nDCG@5 et MRR@10.
7. Viser le chemin : question + photographie, analyse VLM, recherche, fusion, reranking, preuves, réponse citée.
8. Conserver le RAG contrôlé, les cinq index historiques et le mode Agent expérimental.

### Écarts de la Partie I, non corrigés ici

La comparaison mot à mot avec l'Étape 1 du professeur est impossible tant que le document original n'est pas fourni. Les écarts déjà écrits dans la Partie I, et qui restent ouverts, sont les suivants.

| Sujet | État livré |
| --- | --- |
| Corpus | Un article scientifique public, pas un corpus de maintenance |
| Table 2 | Non validée, non indexée comme tableau structuré |
| CLIP | Indexé, absent du classement |
| Nouveau PDF | Texte seulement |
| Agent | Présent, non fiable, sans repli vers le RAG |
| Mesure | Quelques questions contrôlées, aucune exactitude globale |
| Référence Git | Le commit `5c86fbb` ne contient pas les documents de soutenance ajoutés ensuite |

Ces points ne sont pas traités dans cette étude.

## 3. Tableau des écarts — Étape 2

| Exigence | État | Écart | Dépendance | Risque et validation |
| --- | --- | --- | --- | --- |
| VLM sur photographie d'équipement | Non réalisé | Le VLM ne décrit que trois figures de l'article | Ollama `qwen2.5vl:3b` déjà présent | Ne pas confondre ces figures avec des photos d'équipement. Validation : clichés synthétiques non confidentiels, puis relecture humaine |
| Étiquettes, voyants, schémas | Non réalisé sur ce type d'image | Aucune photo de ce genre n'a été soumise pendant l'audit | Jeu de photos autorisées | Le code demande déjà au modèle de signaler un texte illisible. Cela ne prouve pas qu'il lit une étiquette |
| 800 à 1 500 exemples vérifiés | Non réalisé | Seules quelques questions de l'article sont contrôlées | Documents sources et relecteurs | Fabriquer des exemples et les dire vérifiés serait une erreur. Validation : double lecture et provenance |
| Séparation des jeux | Non réalisé | Pas de jeu étiqueté | Identifiant de document ou d'équipement | Une coupe aléatoire de passages d'une même page ferait fuir le test |
| Recherche sans reranker | Réalisé pour l'article | Ordre E5 et règles hiérarchiques, sans nDCG | Index existants | Base de comparaison future, pas un score de l'Étape 2 |
| Reranker multilingue | Non réalisé | Aucun modèle de rerank dans le code ni dans les exigences installées | Poids à choisir, espace disque | Voir la section 6. Aucun poids n'a été installé |
| Adaptation locale | Non réalisé | Aucun entraînement | Jeu vérifié, puis un petit encodeur | Un fine-tuning avant le jeu vérifié n'est pas interprétable |
| nDCG@5 et MRR@10 | Non réalisé | Pas d'annotations de pertinence | Jeu de test gelé | Les formules sont définies en section 6. Aucune valeur n'a été calculée |
| Chaîne photo + question | Non réalisé | Le service ne prend qu'une question texte | Nouveau contrat à côté de `executer` | Le RAG actuel doit rester le chemin sans photo |
| Conserver index, RAG et agent | Réalisé | Rien n'a été retiré pendant cet audit | Discipline de branche | Tout ajout doit écrire dans de nouvelles tables ou de nouveaux fichiers |

## 4. Audit VLM et matériel

Mesures du 1er décembre 2026.

| Élément | Mesure |
| --- | --- |
| Machine | Apple M4, 10 cœurs |
| Mémoire physique | 16 Gio (`17179869184` octets) |
| Instantané mémoire | 4 432 pages libres, compresseur actif, historique d'échanges disque élevé |
| Disque données | 228 Gio, 176 Gio utilisés, 10 Gio disponibles, 95 % |
| Ollama | 0.40.16, dossier modèles 4,8 Gio |
| Cache Hugging Face | 1,7 Gio |

Modèles Ollama présents, sans téléchargement :

| Nom | Fichier | Paramètres | Quantification | Contexte annoncé par Ollama | Capacité |
| --- | ---: | --- | --- | ---: | --- |
| `qwen2.5vl:3b` | 3,20 Gio | 3,8 B | Q4_K_M | 128 000 | vision et texte |
| `qwen2.5:3b` | 1,93 Gio | 3,1 B | Q4_K_M | 32 768 | texte et outils |

Le contexte annoncé par Ollama n'est pas le contexte utilisé. Les descriptions de figures demandent `num_ctx` 8192 et `num_predict` 900. Le RAG texte réserve une fenêtre de 4096 tokens. Charger le VLM avec une fenêtre de 128 000 tokens n'a pas été testé et n'est pas réaliste dans 16 Gio.

Le VLM a déjà tourné sur cette machine pour les trois schémas de l'article. Cette étude ne l'a pas relancé. Aucune durée nouvelle n'est donc donnée. Le chemin existant envoie le PNG en base64 à `http://127.0.0.1:11434/api/chat`, avec température 0, et attend un JSON : éléments visibles, liaisons, description, incertitudes. Le fichier écrit reste un brouillon.

Faisabilité d'une photographie d'équipement :

- Le modèle installé accepte une image. Le brancher sur une photo synthétique ne demande pas un nouveau téléchargement.
- Cela n'a pas été fait ici. La capacité à lire une étiquette, un voyant ou une plaque n'est donc pas mesurée.
- Les schémas déjà vus sont des figures de papier, nettes, avec peu de texte. Une photo de terrain ajoute flou, reflet, perspective et texte petit. Le résultat peut être inutilisable même si le schéma de l'article a été décrit.
- La consigne actuelle interdit de deviner un texte illisible. Cette règle est réutilisable. Elle ne garantit pas que le modèle s'y tient.
- Faire tourner en même temps Streamlit, E5, Qwen2.5:3b et le VLM sur 16 Gio est un risque. L'instantané mémoire montrait peu de pages libres et un compresseur déjà chargé. Il faudra mesurer la mémoire au repos, puis avec un seul appel VLM, avant d'enchaîner les modèles.
- Le disque a 10 Gio libres. Un modèle supplémentaire de plusieurs gigaoctets peut bloquer la machine. Aucun téléchargement ne doit partir sans un contrôle d'espace.

## 5. Faisabilité du dataset vérifié

Le professeur, selon la mission, demande 800 à 1 500 exemples vérifiés. Le dépôt n'en contient pas.

Un exemple cible, encore à créer :

| Champ | Sens |
| --- | --- |
| `question` | Question en français ou en anglais |
| `passage_id` | Identifiant stable du passage, de la cellule ou de la relation |
| `passage` | Texte candidat, recopié |
| `pertinence` | Grade, par exemple 0 non pertinent, 1 partiel, 2 pertinent |
| `provenance` | Document, page, équipement si connu, et personne qui a vérifié |
| `jeu` | `train`, `validation` ou `test`, attribué par document |

Sources réellement disponibles :

- `attention.pdf` et ses JSON validés. Ils permettent quelques dizaines de questions au plus, pas 800 exemples indépendants.
- Les PDF synthétiques des tests. Ils ont servi à l'isolation, puis leurs vecteurs ont été supprimés. Ce ne sont pas des exemples vérifiés de maintenance.
- Aucune photographie d'équipement autorisée n'est dans le projet.
- Aucun manuel industriel n'est dans le projet. En ajouter un confidentiel est hors de cette étape.

Règles de séparation à respecter plus tard :

- Couper par document, ou par équipement, jamais au hasard parmi les passages d'une même page.
- Le test ne doit contenir ni la question, ni un passage voisin déjà vu à l'entraînement.
- Les faits de l'article ne doivent pas servir d'étiquette pour un autre document.
- Une réponse `verifiee` du RAG actuel n'est pas, à elle seule, un exemple d'entraînement : elle dépend du système que l'on veut mesurer.

Vérification humaine : reprendre le principe déjà utilisé pour les tableaux et les figures. Deux lectures, un statut, et le refus de convertir un doute en exemple positif. Le temps n'a pas été chronométré. À titre d'ordre de grandeur, 1 000 exemples relus sérieusement représentent plusieurs journées, pas une soirée. Ce chiffre est une estimation, pas une mesure.

Ressources : le fichier d'exemples lui-même est petit. Le coût est humain. Aucun GPU distant n'est disponible dans le projet. L'entraînement éventuel devra tenir sur le M4 et 16 Gio, donc sur un petit encodeur, après le gel du jeu de test.

## 6. Choix de reranking à expérimenter

Aucun de ces choix n'est installé, sauf la recherche actuelle. Les tailles de modèles cités plus bas sont des ordres de grandeur publics, pas des fichiers pesés sur cette machine.

### A. Recherche actuelle, sans reranker

C'est le seul chemin mesuré. E5 classe, puis les règles gardent une cellule unique ou une relation. Pour les questions déjà structurées, le reranker n'apporte rien : la cellule validée répond avant le classement. Pour le texte libre, l'ordre E5 est la base. Avantage : aucun téléchargement, latence déjà observée faible quand la preuve est structurée. Limite : nDCG et MRR n'ont pas été calculés.

### B. Petit reranker multilingue, à expérimenter en premier

Piste compatible avec le matériel : un cross-encoder multilingue de la classe MiniLM, de l'ordre de 100 à 200 Mo, chargé avec `sentence-transformers`, déjà présent. Il rerankerait les 20 à 50 passages déjà ramenés par E5, pas toute la base. La licence devra être lue avant le téléchargement. La qualité en français technique est inconnue ici. C'est le premier essai recommandé, parce qu'il laisse assez de mémoire pour Qwen et parce que 10 Gio de disque libre interdisent un gros modèle.

### C. Reranker plus fort

Un modèle du type BGE-reranker multilingue, souvent de l'ordre du gigaoctet, peut être meilleur et peut aussi saturer le disque ou la mémoire à côté des deux Qwen. Il ne faut pas le télécharger tant que l'espace libre n'a pas été revu et que le petit modèle n'a pas été mesuré.

### D. Adaptation locale

Elle n'a de sens qu'après au moins 800 exemples vérifiés et un jeu de test intouché. Sur 16 Gio, l'adaptation visée est un petit encodeur, pas un modèle de 7 B. Aucune bibliothèque d'entraînement n'a été ajoutée.

### E. Faire reranker par Qwen2.5:3b

Aucun fichier nouveau. Le modèle est déjà là. Les contrôles de la Partie I montrent qu'il oublie des outils et invente des arguments. L'utiliser comme juge de pertinence demanderait une mesure séparée. Ce n'est pas le choix de départ.

### Métriques, non calculées

- nDCG@5 : pour chaque question de test, regarder les 5 passages classés, accorder plus de poids aux premiers rangs, et normaliser par le classement idéal des grades. Il faut des grades, pas seulement oui/non.
- MRR@10 : inverse du rang du premier passage pertinent, dans les 10 premiers, puis moyenne sur les questions. Il faut savoir quel passage est pertinent.
- Les deux métriques se calculent sur le test seulement. Les publier sur les questions de démonstration de l'article les surestimerait.

Critère de comparaison futur : le reranker doit battre l'ordre E5 sur le test, sans dégrader les réponses structurées déjà `VERIFIEE`. Tant que ce test n'existe pas, aucun reranker n'est choisi comme solution du projet.

## 7. Architecture cible V2

Le service actuel reste la porte d'entrée. Une photo est un entrée facultative. Sans photo, le chemin RAG ne change pas.

```text
Question
  └─ si aucune photo : Service.executer actuel
       ├─ rag contrôlé
       └─ agent expérimental, inchangé

Question + photographie
  └─ VLM (brouillon + incertitudes)
       └─ texte de recherche
            └─ index existants, en lecture
                 └─ fusion avec le brouillon VLM
                      └─ reranker sur les candidats
                           └─ contrôle de citation déjà écrit
                                └─ réponse, sources, incertitudes
```

Règles de cette cible :

- Ne pas réécrire les cinq tables historiques.
- Ne pas retirer le mode Agent.
- Le brouillon VLM n'est pas une citation `verifiee`.
- Une étiquette lue sur une photo n'est un fait que si un passage du document la confirme, ou si une relecture humaine l'a validée.
- Les nouveaux vecteurs, s'il en faut, vont dans une nouvelle table.
- Table 2 reste exclue.

## 8. Plan de réalisation

Ce plan n'est pas commencé.

1. Déposer la feuille de route originale dans `docs/partie_2/` et réviser ce tableau si le texte du professeur diffère.
2. Libérer ou confirmer l'espace disque. Seuil pratique : garder plusieurs gigaoctets libres après tout téléchargement.
3. Mesurer un appel VLM au repos, sur une image synthétique créée pour l'expérience, sans donnée d'entreprise. Enregistrer mémoire, durée et incertitudes. Ne pas traiter ce résultat comme une validation.
4. Écrire le contrat d'exemple et le protocole de double lecture.
5. Constituer le jeu, coupé par document, avec un test gelé. S'arrêter si le nombre vérifié est trop bas pour 800.
6. Calculer nDCG@5 et MRR@10 de l'ordre E5 actuel sur ce test. C'est la référence.
7. Essayer un seul petit reranker multilingue. Comparer à la référence. Décider ensuite, seulement si le disque et la mémoire le permettent, d'un modèle plus fort ou d'une adaptation.
8. Brancher la photo comme entrée facultative, après le RAG, sans remplacer `executer`.
9. Étendre les tests. Ne pas déclarer l'étape validée sur les questions de l'article.

MCP, les tickets et la Partie III restent hors de ce plan.

## 9. Critères de validation

L'Étape 2 ne pourra être dite validée que si tous les points suivants sont mesurés, pas seulement décrits.

- Le VLM a été exécuté sur des photos non confidentielles, et les erreurs de lecture sont comptées par un humain.
- Le jeu contient entre 800 et 1 500 exemples, chacun avec provenance et grade, et le test n'a pas servi à l'entraînement.
- nDCG@5 et MRR@10 sont publiés pour la recherche sans reranker et pour le reranker retenu, sur le même test.
- Les réponses structurées de la Partie I restent `VERIFIEE` sur les questions déjà contrôlées.
- Les cinq index restent à 25, 24, 3, 3 et 7, sauf décision écrite de les reconstruire.
- La collection de test est nettoyée ou isolée.
- Aucune photo confidentielle n'a été lue par le modèle.

Aujourd'hui, aucun de ces critères n'est atteint.

## 10. Risques et points bloquants

| Point | Effet |
| --- | --- |
| Feuille de route absente du dépôt | L'Étape 2 ci-dessus suit la mission du 1er décembre, pas un texte de cours vérifié |
| 10 Gio libres sur un disque plein à 95 % | Un téléchargement de modèle peut échouer ou remplir le volume |
| 16 Gio et compresseur déjà actif | VLM + LLM + E5 ensemble peuvent swapper ou échouer |
| Pas de jeu vérifié | Aucun fine-tuning et aucun nDCG honnête |
| VLM seulement connu sur trois schémas | Une démo sur une photo d'équipement serait une nouvelle expérience |
| Corpus unique | Un reranker réglé sur l'article peut ne rien valoir sur un manuel |
| Agent non fiable | Il ne doit pas devenir le juge du reranking sans mesure |
| Fichiers de soutenance non commités | La référence `5c86fbb` ne les contient pas |

Point bloquant principal : sans documents sources autorisés et sans exemples vérifiés, l'implémentation d'un reranker ou d'un fine-tuning n'aurait pas de critère d'arrêt. L'étape suivante utile est de retrouver la feuille de route et de définir le jeu de données, pas d'installer un modèle.
