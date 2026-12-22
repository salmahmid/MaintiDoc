# Sécurité des tickets fictifs — 4 décembre 2026

Statut : `IMPLEMENTED_AND_TESTED` sur le serveur en mémoire `ServeurSimulation`. Aucun ticket industriel n'existe.

Le jeton est émis par `approuver_brouillon` après `preparer_brouillon`. Il est lié à l'utilisateur, à l'équipement et au texte exact, et il expire au bout de 900 secondes d'horloge injectée. Une empreinte SHA-256 calculée hors du serveur est refusée. Un champ `approved` n'existe pas dans l'API de création.

| Contrôle | Résultat observé |
| --- | --- |
| Historique `EQ-DEMO-POMPE` | événement fictif renvoyé au lecteur |
| Tickets ouverts | liste vide, puis un ticket après création |
| Brouillon | statut `brouillon`, nombre de tickets inchangé |
| Approbation | jeton émis, ticket encore absent |
| Création | un ticket `ouvert` |
| Rejeu exact | même numéro, toujours un seul ticket ouvert |
| Sans jeton | `JetonInvalide` |
| Après annulation | `JetonInvalide` |
| Contenu modifié | `JetonInvalide` |
| `demo-collegue` avec le jeton de `demo-technicien` | `JetonInvalide` |
| `EQ-DEMO-INCONNU` et `POMPE-REELLE` | `AutorisationRefusee` |
| Jeton après 1 000 secondes simulées | `JetonExpire` |
| `pilotage_machine` | exception, action inconnue |
| Lecteur qui crée | `AutorisationRefusee` |

Les identifiants réels et les données E2S ne sont pas lus. Le module n'importe ni `psycopg` ni `socket`.
