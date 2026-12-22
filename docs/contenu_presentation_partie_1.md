# Contenu de présentation — Partie I

Neuf diapositives pour la soutenance. Le texte « à afficher » est volontairement court. Les notes orales sont le discours. Aucun chiffre de ce document ne vient d'une mesure nouvelle : ils reprennent les contrôles du 30 novembre 2026 et les revérifications du 1er décembre 2026.

Le corpus expérimental est l'article *Attention Is All You Need* (`data/attention.pdf`). Ce n'est pas un manuel de maintenance. L'ingestion d'un PDF ajouté est textuelle seulement : ses tableaux et ses figures ne sont pas validés.

## Diapositive 1 — Page de garde

**Titre :** MaintiDoc : assistant documentaire multimodal et agentique

**À afficher :**

- Partie I — prototype universitaire
- Corpus expérimental : *Attention Is All You Need*
- Deux modes : RAG contrôlé et Agent LangChain expérimental
- Sauvegarde locale : branche `main`, commit `5c86fbb`

**Visuel :** titre seul, avec le nom du document de test sous le sous-titre. Pas de capture d'écran inventée.

**Notes orales :** MaintiDoc répond à une question à partir d'un document, puis montre la source. La Partie I s'arrête à ce prototype. La Partie II n'est pas commencée. L'article sert à mesurer le système sur un PDF connu, pas à simuler un dossier industriel.

## Diapositive 2 — Contexte et problématique

**Titre :** Retrouver un fait dans un document, sans l'inventer

**À afficher :**

- Un technicien cherche une valeur, un schéma ou une consigne dans un PDF.
- Un modèle de langue peut répondre de mémoire et se tromper.
- Le besoin de la Partie I : une réponse liée à une source contrôlée.
- Le corpus choisi est un article scientifique public, pas une notice confidentielle.

**Visuel :** trois cases côte à côte — question, document, source citée. Une quatrième case, barrée dans le discours, représente une réponse sans source.

**Notes orales :** Le problème visé est celui d'un technicien de maintenance : la mauvaise valeur peut être plus grave qu'une absence de réponse. MaintiDoc préfère dire que l'information est absente. Pour cette partie, les preuves structurées viennent d'un seul article de 11 pages. Il ne faut pas généraliser ce résultat à un parc de machines.

## Diapositive 3 — Objectifs et périmètre

**Titre :** Ce que la Partie I réalise

**À afficher :**

- Extraire et découper `attention.pdf`.
- Indexer le texte avec E5 dans PostgreSQL/PGVector.
- Rendre interrogeables 2 tableaux validés et 3 figures validées.
- Vérifier les citations et refuser une information absente.
- Comparer un agent LangChain expérimental au RAG.
- Indexer le texte d'un nouveau PDF dans une collection séparée.

**Hors périmètre :** Partie II, connecteurs externes, ajustement des modèles, validation multimodale des PDF ajoutés.

**Visuel :** deux colonnes, « inclus » et « hors périmètre ».

**Notes orales :** Table 2, page 8, reste `REVIEW_REQUIRED`. Elle n'est pas une source structurée. Un PDF déposé ensuite n'apporte que son texte.

## Diapositive 4 — Architecture globale

**Titre :** Du PDF à la réponse contrôlée

**À afficher :**

```text
PDF
 ├─ texte ──────────► découpage ► E5 ► data_chunks (25)
 ├─ tableaux validés ► cellules ► E5 ► data_maintidoc_table_embeddings (24)
 └─ figures validées ► légendes et descriptions ► E5
                       images CLIP (3 vecteurs, non utilisés pour classer)

Question ► Service.executer
            ├─ rag   : preuve structurée, sinon recherche, puis Qwen2.5:3b
            └─ agent : cinq outils LangChain, puis le même contrôle
```

**Visuel :** reprendre ce schéma. Montrer que l'interface Streamlit appelle `src/service_maintidoc.py` et ne recalcule pas la réponse.

**Notes orales :** Les cinq index de l'article sont séparés de la collection `data_maintidoc_documents_texte`. Au dernier nettoyage, cette collection contenait 0 vecteur. Le repli automatique de l'agent vers le RAG est désactivé : un échec d'agent reste un échec d'agent.

## Diapositive 5 — Extraction et indexation

**Titre :** LlamaIndex, E5, CLIP et PGVector

**À afficher :**

- Lecture : LlamaIndex et PyMuPDF, une unité par page, 11 pages.
- Découpage : `SentenceSplitter`, 448 tokens, recouvrement 50. Limite E5 : 512.
- E5 : `intfloat/multilingual-e5-small`, 384 dimensions, préfixes `passage:` et `query:`.
- CLIP : `openai/clip-vit-base-patch32`, 512 dimensions, 3 vecteurs conservés.
- Base : PostgreSQL 16, image `pgvector/pgvector:pg16`, extension `vector`.
- Volumes mesurés : 25, 24, 3, 3 et 7. Pas d'index HNSW.

**Visuel :** un tableau des cinq tables physiques et de leur nombre de vecteurs. À côté, une note : CLIP est indexé, le classement des réponses utilise les légendes et les descriptions.

**Notes orales :** E5 représente le sens du texte dans un espace de 384 nombres. CLIP fait la même chose pour une image, mais la comparaison a montré qu'il retrouvait moins bien la figure demandée que la légende textuelle. `retrieve_multimodal.py` ne consulte donc pas l'index CLIP. Les descriptions d'images ont d'abord été proposées par `qwen2.5vl:3b`, puis validées à la main. Une question ne relance pas le modèle de vision.

## Diapositive 6 — RAG multimodal

**Titre :** Textes, tableaux et figures validées

**À afficher :**

- D'abord une cellule unique, ou une relation de figure validée.
- Sinon : descriptions, légendes, tableaux validés, puis texte.
- Fenêtre Ollama : 4096 tokens, dont 400 réservés à la réponse.
- Citation `verifiee` seulement si l'extrait validé est présent. Un recouvrement de mots ne suffit pas.
- Question composite : chaque partie est vérifiée seule.

**Exemples mesurés :**

- Self-attention, Table 1, page 6 : `O(n^{2} · d)`.
- BLEU du modèle de base, Table 3, page 9 : `25.8`.
- Figure 2 gauche : V rejoint le MatMul supérieur par une branche séparée.
- Température d'huile : `INSUFFICIENT_EVIDENCE`, aucune citation.

**Visuel :** une miniature de la figure 2 gauche et un extrait de la cellule de Table 1. La valeur affichée doit venir du JSON validé, pas d'une réécriture.

**Notes orales :** Une cellule vide reste vide. Une valeur héritée de la ligne de base est étiquetée comme héritée. La formule écrite dans le PDF et le dessin sont deux sources distinctes : V n'arrive pas sur SoftMax dans la figure validée. Le 1er décembre, la question française sur la complexité par couche a été reconnue comme cette cellule. Avant la correction, les en-têtes anglais n'étaient pas rapprochés de « complexité par couche », et le modèle répondait à tort à propos des 6 couches.

## Diapositive 7 — LangChain et Qwen2.5:3b

**Titre :** Un agent expérimental, puis un contrôle

**À afficher :**

- Modèle : `qwen2.5:3b`, servi par Ollama en local, température 0.
- Cinq outils : `lookup_table_value`, `lookup_figure_relations`, `search_validated_tables`, `search_technical_figures`, `search_document_text`.
- Au plus 6 appels du modèle.
- Le contrôleur s'applique après l'agent. Il ne remplace pas l'agent par le RAG.

**Observations :**

- « What is the per-layer complexity of self-attention? » : `VERIFIEE`, outil `lookup_table_value`, 3,379 s, le 1er décembre.
- « What is the serial number of the equipment? » : `ERREUR`, aucun outil, 3,973 s, le 30 novembre.
- La même question française de complexité, en mode agent : `ERREUR`, aucun outil, 2,894 s, le 1er décembre.

**Visuel :** une flèche « modèle choisit un outil », puis une seconde flèche « contrôleur accepte ou refuse ». Ne pas dessiner un routeur caché : le choix reste celui du modèle.

**Notes orales :** Qwen2.5:3b peut n'appeler aucun outil, en choisir un autre, ou inventer un argument. Des descriptions d'outils trop longues ont déjà produit des générations vides. L'agent n'est proposé que pour `attention.pdf`, parce que ses outils ne sont pas limités au document sélectionné.

## Diapositive 8 — Interface et démonstration

**Titre :** Streamlit : Questions, Documents, Technique

**À afficher :**

- Adresse locale : `http://127.0.0.1:8501`.
- Document par défaut : `attention.pdf`. Mode par défaut : RAG contrôlé.
- Documents : 3 figures, Table 1 et Table 3 validées, Table 2 en `REVIEW_REQUIRED`.
- Dépôt d'un PDF : 20 Mo au plus, puis bouton **Indexer le texte**.
- Le nouveau document reste textuel. L'agent y est masqué.

**Visuel :** prévoir trois captures réelles le jour de l'oral : la page Documents, une réponse `VERIFIEE` avec sa citation, et le masquage de l'agent sur un PDF ajouté. Ne pas insérer une capture fictive dans les diapositives avant de l'avoir prise.

**Notes orales :** L'interface appelle le service existant. Le parcours automatique `AppTest` a vérifié les trois pages, le document par défaut et le masquage de l'agent. Après le redémarrage du 1er décembre, la question de complexité a été vérifiée dans Chrome : statut `VERIFIEE`, valeur `O(n^{2} · d)`. Cette vérification ne couvre pas, à elle seule, tout le scénario de soutenance.

## Diapositive 9 — Tests, limites et conclusion

**Titre :** Ce qui est mesuré, et ce qui ne l'est pas

**À afficher :**

- Tests du 30 novembre : interface, état final, ingestion. Codes de sortie 0.
- Index avant et après : 25, 24, 3, 3, 7. Table 2 : 0 vecteur.
- Ingestion synthétique : 3 passages, code `AX-440` isolé, puis vecteurs supprimés.
- Aucune exactitude globale n'est calculée sur ces quelques questions.

**Limites :**

- Un seul PDF a des tableaux et des figures validés.
- CLIP n'est pas utilisé pour classer.
- L'agent reste peu fiable.
- Un PDF ajouté n'a pas de faits structurés.

**Visuel :** le tableau des cinq volumes, puis trois limites en bas de diapositive.

**Notes orales :** La contribution de la Partie I est un parcours contrôlé : extraction, indexation, preuve structurée, citation et refus. Le résultat sur cet article ne mesure pas un manuel de maintenance. La suite possible, hors de cette soutenance, serait d'étendre la validation aux nouveaux PDF et de fiabiliser l'agent, après une nouvelle mesure.
