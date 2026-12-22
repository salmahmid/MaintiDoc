# Questions et réponses — soutenance de la Partie I

Réponses courtes, limitées à ce que le projet implémente. Le corpus expérimental est `data/attention.pdf`. Les mesures citées ont été exécutées le 30 novembre 2026 ou revérifiées le 1er décembre 2026. Elles ne donnent pas un taux de réussite général.

## 1. Qu'est-ce que le RAG ?

RAG signifie recherche puis génération. MaintiDoc cherche d'abord des passages, des cellules ou des relations dans les index, puis demande à `qwen2.5:3b` de répondre à partir de ces extraits. Si une cellule validée ou une relation validée identifie déjà le fait, le modèle n'est pas appelé.

## 2. Pourquoi utiliser PGVector ?

Les vecteurs sont stockés dans PostgreSQL grâce à l'extension `vector`. Le projet peut ainsi garder le texte, les métadonnées et les vecteurs dans la même base. L'image utilisée est `pgvector/pgvector:pg16`. Le conteneur du projet s'appelle `maintidoc-postgres`.

## 3. Que sont les embeddings ?

Un embedding est une liste de nombres qui représente un texte ou une image. Deux contenus proches ont des vecteurs proches. E5 produit des vecteurs de texte de 384 dimensions. CLIP produit des vecteurs d'image de 512 dimensions.

## 4. Pourquoi E5-small ?

Le modèle retenu est `intfloat/multilingual-e5-small`. Il est multilingue, assez léger pour tourner sur le Mac utilisé, et il tient dans une limite de 512 tokens. Les passages reçoivent le préfixe `passage:` et les questions le préfixe `query:`. Le même modèle sert au texte, aux cellules, aux légendes, aux descriptions et aux PDF ajoutés.

## 5. Pourquoi CLIP ?

CLIP a été utilisé pour représenter les trois figures validées. L'index contient 3 vecteurs. La comparaison avec les légendes a montré que le classement visuel retrouvait moins bien la figure demandée. Le classement final ne consulte donc pas cet index. Les vecteurs sont conservés.

## 6. Pourquoi utiliser un VLM ?

Un VLM est un modèle qui lit une image. `qwen2.5vl:3b` a servi à proposer un brouillon de description pour chaque figure, dans `describe_figures.py`. Ce brouillon n'est pas relu à chaque question. Seules les descriptions validées sont indexées : 7 vecteurs.

## 7. Pourquoi une validation humaine ?

Le modèle de vision et l'extraction automatique peuvent mal lire un schéma ou une cellule. Une personne a validé Table 1, Table 3 et les trois figures. Table 2 est restée `REVIEW_REQUIRED`. Le système ne transforme pas cette grille en fait. Une cellule vide n'est pas convertie en zéro.

## 8. Qu'est-ce que LlamaIndex ?

LlamaIndex est la bibliothèque qui lit le PDF, découpe le texte et écrit les vecteurs dans PGVector. Le découpage utilise `SentenceSplitter`, avec 448 tokens et un recouvrement de 50. La version mesurée est LlamaIndex Core 0.14.26. PyMuPDF 2.2 ouvre les pages.

## 9. Qu'est-ce que Qwen ?

Qwen2.5:3b est le modèle de langue qui rédige la réponse quand aucune preuve structurée ne suffit. Il tourne en local. Qwen2.5-VL 3B est un autre modèle, utilisé seulement pour les brouillons de figures. Le petit modèle de langue se trompe parfois et peut répondre sans appeler d'outil.

## 10. Pourquoi utiliser Ollama ?

Ollama sert les deux modèles sur la machine, à l'adresse `http://127.0.0.1:11434`. La version relevée est 0.40.16. Aucun appel à un service de génération externe n'est nécessaire. La fenêtre compte 4096 tokens, dont 400 sont réservés à la réponse.

## 11. Quel est le rôle de LangChain ?

LangChain construit l'agent expérimental. Le modèle reçoit cinq outils et décide lui-même lequel appeler. Le projet utilise LangChain 1.5.2 et LangGraph 1.2.24. Le nombre d'appels du modèle est limité à 6. LangChain ne remplace pas le contrôle des citations.

## 12. Quelle différence entre RAG et Agent ?

Le RAG suit un ordre fixe : preuve structurée, puis recherche hiérarchique, puis génération, puis vérification. L'agent laisse `qwen2.5:3b` choisir un outil. Le RAG est le mode par défaut et le mode fiable. L'agent est expérimental, réservé à `attention.pdf`, et son échec n'est pas masqué par un repli vers le RAG.

## 13. Comment les sources sont-elles vérifiées ?

Une citation est `verifiee` si le passage cité contient l'extrait validé, ou si la colonne et la valeur exacte sont confirmées. Un simple partage de mots est `non verifiable`. Pour un PDF ajouté, `verifiee` signifie que la phrase est recopiée depuis le texte de ce document et de cette page. Cela ne valide ni un tableau ni une figure de ce PDF.

## 14. Comment éviter les hallucinations ?

Trois barrières sont en place. D'abord, une cellule ou une relation validée répond sans laisser le modèle reformuler le fait. Ensuite, le contrôleur refuse une citation qui ne contient pas la preuve. Enfin, une information absente reçoit `INSUFFICIENT_EVIDENCE`. Exemple mesuré : la température d'huile du compresseur a été déclarée absente, sans citation. Ces barrières réduisent les inventions ; elles ne garantissent pas toutes les formulations libres.

## 15. Pourquoi Table 2 n'est-elle pas indexée ?

Son statut est `REVIEW_REQUIRED`. La grille extraite n'a pas été validée comme source de faits. Le contrôle du 30 novembre a compté 0 vecteur de Table 2 dans l'index des tableaux. Une question qui demande le BLEU de Table 2 reçoit `INSUFFICIENT_EVIDENCE` et ne ressort pas la valeur 28.4. La prose de la page 8 peut encore contenir des nombres : ils ne deviennent pas des faits de Table 2.

## 16. Comment fonctionne l'ingestion PDF ?

Le fichier est copié sous un nom dérivé de son empreinte SHA-256. Le bouton **Indexer le texte** le découpe et l'ajoute à `data_maintidoc_documents_texte`. Les limites sont 20 Mo, 40 pages et 120 passages. Un PDF illisible ou sans texte est rejeté. Un échec supprime les vecteurs de ce document. Les cinq index de l'article ne sont pas modifiés. Les tableaux et les figures du nouveau PDF ne sont pas validés.

## 17. Quelles sont les limites ?

Un seul PDF possède des tableaux et des figures validés. CLIP ne sert pas au classement. L'agent peut n'appeler aucun outil ou choisir le mauvais. Un PDF ajouté n'est interrogeable que par son texte. Aucune exactitude globale n'a été calculée. Le résultat sur cet article ne se transpose pas tel quel à un manuel de maintenance.

## 18. Quels tests ont été réalisés ?

Le 30 novembre : `tests/test_interface.py`, `tests/test_etat_final.py` et `tests/test_ingestion_texte.py`, tous avec le code de sortie 0. Ils ont contrôlé le catalogue de 11 pages, les cellules `O(n^{2} · d)` et `25.8`, la question composite, le refus de Table 2, l'ingestion synthétique et l'isolation entre documents. Le 1er décembre : la question française de complexité, la relation de V, la question composite et le refus de Table 2 ont été rejoués par le service. AppTest a confirmé le statut `VERIFIEE` pour la complexité. Chrome a confirmé cette même question après le redémarrage. Le scénario oral complet n'a pas été joué comme une seule démonstration.

## 19. Comment le projet pourrait-il évoluer ?

La Partie II n'est pas commencée. Une suite possible serait de valider les tableaux et les figures des nouveaux PDF, de fiabiliser le choix d'outil de l'agent, puis de mesurer ces changements sur plus d'un document. Cette soutenance ne présente pas ces travaux. La sauvegarde actuelle est locale, sur la branche `main`, au commit `5c86fbb`. Aucun dépôt distant n'a été publié.

## 20. Quelle est la contribution principale de cette Partie I ?

La contribution est un assistant qui relie une réponse à une source contrôlée. Il indexe le texte, deux tableaux validés et trois figures validées, vérifie les citations, refuse une information absente et sépare cet article des PDF ajoutés. L'agent LangChain est présent, mais il est montré comme une expérimentation, pas comme le mode fiable.
