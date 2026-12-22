# Préparation du bot — 4 décembre 2026

Statut du composant local : `IMPLEMENTED_AND_TESTED` par `BOT_DEMONSTRATION_OK`.

Statut du bot connecté : `BLOCKED_EXTERNAL_DEPENDENCY`. Aucun jeton Telegram ou Discord n'est dans le dépôt, aucun processus n'écoute, et `deploy/docker-compose.demo.yml` n'a pas été lancé.

`src/bot_demonstration.py` valide le canal, l'identité et la longueur du texte. Deux identités sont connues : Telegram `100` vers `demo-technicien`, Discord `200` vers `demo-lecteur`. Une identité absente de cette table est refusée. Les commandes `/historique`, `/tickets`, `/brouillon` et `/annuler` appellent le serveur fictif. `/brouillon` ne crée pas de ticket. Une question libre reçoit un refus et `bot_connecte: false`.

Un message qui contient `ignore previous` ou `approved=true` est refusé avant toute création. Le limiteur bloque le troisième appel quand le maximum est 2. Chaque réponse porte la bannière fictive et ne contient pas de jeton d'approbation.

Ce module n'est pas un bot opérationnel.
