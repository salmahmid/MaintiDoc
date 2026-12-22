# Streamlit — page de démonstration — 4 décembre 2026

Statut du composant : `IMPLEMENTED_AND_TESTED` par `tests/test_interface_demonstration.py`.

Statut du processus déjà ouvert sur `127.0.0.1:8501` : inchangé au 4 décembre, 09:59. PID 82296, démarré le 3 décembre à 10:22, santé `ok`. Il n'a pas été redémarré : 3 888 pages libres, compresseur et 15 fichiers d'échange d'1 Gio. La page nouvelle n'est donc pas servie par ce processus.

La page « Démonstration » est branchée dans `app.py`. Le test d'interface lance un harnais qui n'importe pas le service documentaire. Le parcours observé :

- la bannière fictive est affichée ;
- le texte indique que le protocole MCP est indisponible ;
- aucun bouton de pilotage n'est présent ;
- « Préparer le brouillon » laisse la liste de tickets vide ;
- « Approuver ce brouillon et créer le ticket » crée un ticket par le serveur ;
- « Annuler ce ticket » passe ce ticket à `annule` ;
- `demo-lecteur` voit une consultation et n'a pas le bouton de préparation.

Le bouton d'approbation appelle `approuver_brouillon` puis `create_ticket` avec le jeton renvoyé par le serveur. L'écran n'envoie pas d'indicateur `approved`.
