# FastAPI — API publique et transport isolé — 4 décembre 2026

## API publique

Statut : `IMPLEMENTED_AND_TESTED` pour le contrat déjà validé.

`GET /health` et `POST /ask` restent les seules routes. Le schéma OpenAPI observé pendant `TRANSPORT_HTTP_DEMONSTRATION_OK` contient exactement ces deux chemins. `POST /ask` accepte seulement la question et, éventuellement, l'identifiant de document. Un champ `mode` ou `approved` est rejeté par le modèle `extra=forbid`. L'API publique n'a pas été relancée : le port 8000 appartient à Docker et n'a pas été touché.

## Transport de démonstration

Statut : `IMPLEMENTED_AND_TESTED` dans `TestClient`, `IMPLEMENTED_NOT_VALIDATED` comme service réseau.

`creer_application_demonstration` expose l'historique, les tickets, le brouillon, l'approbation, la création et l'annulation. Elle n'est pas montée sur l'application publique et aucun processus Uvicorn ne l'écoute. L'en-tête `X-Utilisateur-Demo` choisit un utilisateur déjà inscrit dans le serveur fictif. Ce n'est pas une authentification à publier : quiconque peut envoyer le nom `demo-technicien`. Les mutations restent donc hors de l'API publique.

Un corps contenant `approved: true` reçoit 422 et ne crée pas de ticket. Une création n'aboutit qu'avec le jeton émis par la route d'approbation. Le lecteur reçoit 403. Un autre utilisateur qui présente le jeton reçoit 403. `POST /demonstration/pilotage` répond 404.
