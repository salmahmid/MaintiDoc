# Script de soutenance — Partie I

Durée visée : 6 à 8 minutes. Ce script prépare l'oral. Il ne constate pas qu'une soutenance a déjà été jouée du début à la fin.

Les résultats marqués « déjà mesuré » viennent d'une exécution réelle : tests du 30 novembre 2026, ou contrôles du service et d'AppTest le 1er décembre 2026. La question de complexité a aussi été vérifiée dans Chrome après le redémarrage de Streamlit. Les autres étapes restent à montrer dans le navigateur le jour de l'oral.

Corpus : `data/attention.pdf`, article *Attention Is All You Need*. Aucune donnée industrielle.

## Avant d'entrer

Le serveur Streamlit de MaintiDoc doit déjà répondre sur `http://127.0.0.1:8501`. Ne pas lancer un second serveur. Vérifier sur la page Technique les volumes 25, 24, 3, 3 et 7.

La collection des PDF ajoutés a été mesurée à 0 vecteur après le nettoyage du test d'ingestion. Le petit PDF synthétique n'est donc pas déjà indexé. L'étape 8 ne se fait que si un PDF d'une page peut être préparé sans donnée confidentielle.

## 1. Présenter MaintiDoc — 40 secondes

**Action :** dire le nom, le besoin et le périmètre.

**Phrase :** MaintiDoc répond à une question à partir d'un document et montre la source. La Partie I utilise l'article *Attention Is All You Need* comme corpus expérimental. Le mode fiable est le RAG contrôlé. L'agent est une expérimentation.

**Preuve à montrer :** la diapositive de garde. Aucune mesure n'est affichée à cette étape.

**Déjà exécuté :** non. C'est le discours d'ouverture.

## 2. Ouvrir Streamlit — 30 secondes

**Action :** ouvrir `http://127.0.0.1:8501` dans Chrome et montrer la page Questions.

**Résultat attendu :** le document sélectionné est `attention.pdf` et le mode est RAG contrôlé.

**Preuve à montrer :** le sélecteur de document et le choix de mode.

**Déjà exécuté :** le serveur a répondu HTTP 200 le 1er décembre, processus 74411. Le parcours complet des trois pages a été fait par `AppTest`, pas comme une soutenance filmée.

## 3. Montrer l'article — 45 secondes

**Action :** ouvrir la page Documents.

**Résultat attendu :** trois figures validées, dont `figure_2_left_page_4`. Table 1 et Table 3 sont validées. Table 2 porte `REVIEW_REQUIRED`.

**Preuve à montrer :** l'identifiant de la figure 2 gauche et le statut de Table 2.

**Déjà exécuté :** le catalogue et les statuts sont couverts par les tests. L'affichage dans Chrome de cette page n'a pas été rejoué pour ce dossier.

## 4. Complexité du self-attention — 1 minute

**Question exacte :**

« Quelle est la complexité par couche du mécanisme de self-attention dans le Transformer ? »

**Résultat attendu :** statut `VERIFIEE`. Valeur `O(n^{2} · d)`. Source : Tableau 1, page 6, ligne Self-Attention, colonne Complexity per Layer. Citation `verifiee`.

**Preuve à montrer :** la valeur, la référence du tableau et le statut de la citation.

**Déjà mesuré :** le 1er décembre, `Service.executer` a retourné ce résultat en 0,009 s, avec une citation. AppTest a affiché `Statut : VERIFIEE — Vérifiée` en 0,008 s. La même question a été vérifiée dans Chrome après le redémarrage. Avant la correction des libellés, le service répondait `INSUFFICIENT_EVIDENCE` et parlait de 6 couches.

## 5. Relation de la figure 2 gauche — 1 minute

**Question exacte :**

« Comment V rejoint-il le MatMul supérieur ? »

**Résultat attendu :** V rejoint le MatMul supérieur par une branche séparée. Source : `figure_2_left_page_4`, page 4. La réponse ne fait pas arriver V sur SoftMax.

**Preuve à montrer :** la figure dans la page Documents, puis la citation de la relation validée.

**Déjà mesuré :** le 1er décembre, le service a retourné `VERIFIEE`, avec la relation `V → le MatMul supérieur (branche_separee)`. Ce contrôle n'a pas été refait dans Chrome pour ce dossier.

## 6. Question composite — 1 minute

**Question exacte :**

« Quel est le BLEU du modèle base et comment V rejoint-il le MatMul supérieur ? »

**Résultat attendu :** statut global `VERIFIEE`. Deux sous-demandes `VERIFIEE`. La première donne `25.8`, Tableau 3, page 9, ligne base. La seconde reprend la relation de la figure 2 gauche.

**Preuve à montrer :** la liste des sous-demandes et leurs statuts.

**Déjà mesuré :** le 30 novembre et de nouveau le 1er décembre, les deux parties étaient `VERIFIEE`. L'affichage des sous-demandes dans Chrome n'a pas été rejoué pour ce dossier.

## 7. Refus d'une information absente — 45 secondes

**Question exacte :**

« Quelle est la température d'huile du compresseur ? »

**Résultat attendu :** statut `INSUFFICIENT_EVIDENCE`, aucune citation vérifiée, et une phrase indiquant que l'information est absente. Aucun nombre inventé.

**Preuve à montrer :** le statut et l'absence de citation.

**Déjà mesuré :** le 30 novembre, en 5,436 s, la réponse était : « La température d'huile du compresseur n'est pas mentionnée dans les passages fournis. L'information est absente des documents. » Ce refus passe par la recherche et Qwen. Il peut prendre quelques secondes. Il n'a pas été rejoué dans Chrome pour ce dossier.

## 8. PDF synthétique — 1 minute, seulement si le fichier est prêt

**Action :** déposer un PDF d'une page qui contient uniquement « Le code de la pompe P-17 est AX-440. » Cliquer sur **Indexer le texte**. Sélectionner ce document et demander : « Quel est le code de la pompe P-17 ? »

**Résultat attendu :** l'état devient `TEXTE_INDEXE`. La réponse recopie `AX-440`, cite la page 1, et rappelle que les tableaux et les figures de ce document ne sont pas validés. Les cinq volumes de l'article restent 25, 24, 3, 3 et 7. Sur ce même PDF, « Quel est le BLEU du modèle base ? » doit être déclaré absent, sans reprendre `25.8`.

**Preuve à montrer :** la fiche du document, la citation du nouveau fichier, puis les compteurs de la page Technique.

**Déjà mesuré :** le test automatique du 30 novembre a indexé un PDF synthétique de 3 passages, obtenu `AX-440` avec une citation vérifiée, refusé le BLEU sur ce document, puis supprimé les vecteurs. La collection était ensuite à 0. Le dépôt dans Chrome n'a pas été exécuté pour préparer ce dossier. Si le PDF n'est pas prêt, sauter l'étape et le dire.

## 9. Mode Agent — 45 secondes

**Action :** revenir à `attention.pdf`. Le choix Agent réapparaît. Expliquer qu'il s'agit d'une expérimentation.

**Question possible, déjà observée comme un échec :**

« What is the serial number of the equipment? »

**Résultat déjà mesuré le 30 novembre :** mode exécuté `agent`, statut `ERREUR`, aucun outil, message « Aucun fait n'est établi. », 3,973 s.

**Contre-exemple déjà mesuré le 1er décembre :** « What is the per-layer complexity of self-attention? » a donné `VERIFIEE`, avec l'outil `lookup_table_value`. La formulation française de la complexité, posée à l'agent le même jour, n'a appelé aucun outil et a donné `ERREUR`.

**Preuve à montrer :** le mode exécuté et la présence ou l'absence d'un outil. Dire que le RAG n'a pas répondu à la place de l'agent. Dire aussi que l'agent est masqué pour un PDF ajouté.

**À ne pas affirmer :** que l'agent répondra de la même façon pendant l'oral. Qwen2.5:3b varie. Si le temps manque, expliquer cette limite sans relancer une question.

## Fermeture — 20 secondes

Rappeler trois limites visibles : Table 2 n'est pas une source structurée, un PDF ajouté n'a que son texte, et l'agent peut échouer sans être remplacé par le RAG.
