# Architecture préparée du client

Ce document prépare un bot. Il ne le démarre pas. Aucun jeton Telegram ou Discord n'est présent dans le dépôt.

## Place dans le système

```text
Utilisateur identifié
  -> Bot Telegram ou Discord
  -> FastAPI MaintiDoc, déjà limitée au RAG contrôlé
  -> Registre du corpus, seulement si autorisation vérifiable
  -> Workflow fictif de tickets, identifiants EQ-DEMO- uniquement
```

Le bot ne parle pas à PostgreSQL directement et ne parle pas aux conteneurs E2S. Le fichier `deploy/docker-compose.demo.yml` est isolé de ces conteneurs. Il ne doit pas être lancé tant que le disque n'a pas au moins 8 Gio libres et qu'un jeton autorisé n'a pas été fourni hors du dépôt.

## Fonctions prévues

| Fonction | Règle |
| --- | --- |
| Question documentaire | `POST /ask` uniquement. Pas d'agent par défaut |
| Photo | Fichier PNG ou JPEG, taille limitée, puis module photo. Le résultat reste `PENDING_HUMAN_VALIDATION` |
| Historique et tickets | Serveur fictif `tickets_simulation.py`, jamais un équipement réel |
| Approbation | Jeton lié à l'utilisateur et au texte exact, vérifié côté serveur |
| Annulation | Réservée au rôle autorisé à créer |

## Protections prévues

- Les secrets restent dans l'environnement du déploiement, jamais dans le dépôt.
- L'identité du canal n'est pas un droit : le serveur de tickets revérifie le rôle.
- Une question sans passage validé reçoit `INSUFFICIENT_EVIDENCE`.
- Les pièces jointes suivent les contrôles déjà écrits pour les photos : format, taille, répertoire autorisé.
- Le nombre d'appels devra être limité au moment du branchement réel. Cette limite n'est pas active, puisqu'aucun bot n'écoute.
- Les instructions contenues dans un message utilisateur ne changent pas le mode RAG ni les droits.

## État

Le paquet `mcp` n'est pas installé. Le workflow de démonstration utilise LangGraph, déjà présent, et des fonctions Python nommées comme les outils prévus. Ce n'est pas un serveur MCP réseau.
