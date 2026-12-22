# LangGraph et MCP — 4 décembre 2026

## Statut du serveur MCP

`BLOCKED_EXTERNAL_DEPENDENCY`

`importlib` ne trouve pas le paquet `mcp`. La fiche PyPI de `mcp` 2.3.0 a été lue : la roue fait 368 664 octets. Les dépendances annoncées comprennent `httpx2` 2.17.2 (99 039 octets), `mcp-types` 2.3.0 (69 108 octets), `sse-starlette` 3.7.1 (18 969 octets) et `pyjwt` 2.15.1 (33 860 octets), plus des paquets déjà présents comme Pydantic et Uvicorn. Rien n'a été installé. Le disque libre est de 2,3 Gio, sous le seuil de 8 Gio retenu pour les installations lourdes, et l'installation n'était pas autorisée.

`protocole_mcp()` renvoie `paquet_present: false` et `resultat: null`. Aucun test de client MCP vers un serveur MCP local n'a été exécuté. Le message de test `MCP_PROTOCOLE_NON_EXECUTE` le distingue des tests métier.

## Ce qui fonctionne

Le graphe LangGraph existant appelle le même serveur fictif. Les actions testées sont `historique`, `tickets`, `brouillon`, `approuver`, `creer` et `annuler`. L'action `pilotage_machine` lève `Action de démonstration inconnue`. Le graphe n'ouvre ni socket, ni PostgreSQL, ni conteneur E2S.

Statut du graphe : `IMPLEMENTED_AND_TESTED` pour cette démonstration locale. Ce statut ne décrit pas un serveur MCP. Le parcours complet est `PARCOURS_LANGGRAPH_OK` dans `docs/RAPPORT_VALIDATION_INTEGRATION_V3.md`.

L'adaptateur `src/adaptateur_mcp_tickets.py` est testé sans SDK (`ADAPTATEUR_MCP_OK`). Le transport prévu est stdio. Il n'est pas démarré, et `MCP_CLIENT_REEL_ABSENT` confirme qu'aucun client MCP n'a réussi d'appel.
