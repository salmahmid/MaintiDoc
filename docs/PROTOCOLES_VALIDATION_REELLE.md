# Protocoles de validation réelle

Ces protocoles décrivent les essais à lancer lorsque les données et les paquets manquants seront là. Ils n'enregistrent aucun score inventé.

## VLM

1. Déposer une photographie non confidentielle, explicitement autorisée, dans `data/partie_2/photos/`.
2. Vérifier le format avec `analyser_photo_equipement.py`.
3. Mesurer le disque et la mémoire.
4. Lancer un seul appel à `qwen2.5vl:3b`.
5. Conserver le brouillon `PENDING_HUMAN_VALIDATION`.
6. Ne pas l'indexer.

Tant que le dossier ne contient pas d'image, `protocole_vlm` renvoie `BLOQUE` et `resultat_vlm: null`.

## Reranking

Comparer `sans_reranker`, `reranker_initial` et `reranker_adapte` sur les mêmes passages. Calculer nDCG@5 et MRR@10 seulement avec un fichier de jugements vérifiés. Sans jugements, les deux mesures restent nulles au sens JSON `null`.

## MCP

Lorsque le paquet `mcp` sera installé avec autorisation, relier le graphe LangGraph déjà testé aux trois fonctions `get_equipment_history`, `get_open_tickets` et `create_ticket`. Jusque-là le protocole est `BLOQUE`.

## Bot

Fournir le jeton hors du dépôt, puis exercer une question, une photo, un ticket fictif, une approbation et une annulation. Ne pas démarrer `deploy/docker-compose.demo.yml` tant que le disque n'a pas 8 Gio libres.

## Accès

Rejouer les contrôles du serveur fictif : lecteur qui crée, jeton absent, jeton réutilisé, action inconnue, document non autorisé, citation sans page, photo non validée, sources de même sujet et de valeurs différentes.
