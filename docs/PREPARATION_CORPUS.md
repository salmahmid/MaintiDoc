# Préparation du corpus de maintenance

Ce document décrit comment déposer de futurs manuels. Il n'en contient aucun.

## Critères

Un document entre dans l'inventaire seulement s'il est un manuel d'utilisation, un manuel de maintenance, une nomenclature, une notice de sécurité ou une vue éclatée, et s'il concerne une pompe centrifuge ou un ventilateur industriel. Le modèle, la version et la langue doivent être lisibles. La licence ou le droit d'indexation doit être cité. L'identifiant est le SHA-256 du fichier.

`attention.pdf` et les PDF synthétiques `pompe.pdf`, `ventilateur.pdf`, `notice-pompe.pdf` et `notice-ventilateur.pdf` sont exclus.

## Recherche

Les noms KSB, Grundfos, Sulzer, Ziehl-Abegg, ebm-papst et Systemair sont des cibles de recherche. Leur statut dans le code est `a_rechercher`. Ils ne sont pas des documents du projet et aucune licence n'est affirmée.

## Contrôles avant indexation

Le lot refuse une empreinte en double, deux fichiers de même fabricant, modèle, langue et version, une autorisation autre que `autorise_indexation`, et une empreinte différente du fichier. Le corpus n'est prêt que lorsqu'il contient de 30 à 50 documents indexables couvrant les deux familles. L'inventaire `data/corpus/inventaire.json` compte aujourd'hui zéro document.

Une photographie n'est rattachée qu'à des documents déjà autorisés. Sa description reste `PENDING_HUMAN_VALIDATION` et n'est pas indexée.

Aucun téléchargement n'est prévu par cette préparation.
