# Démonstration — Partie I

Durée visée : 6 à 8 minutes. Document de référence : `data/attention.pdf`. Les PDF ajoutés pendant la démonstration doivent être synthétiques et sans donnée industrielle.

Avant de commencer :

```bash
docker compose up -d
ollama list
.venv/bin/streamlit run app.py --server.port 8501 --server.address 127.0.0.1
```

Ouvrir `http://127.0.0.1:8501`. Vérifier que la page Technique indique les cinq volumes 25, 24, 3, 3 et 7.

## 1. Présenter MaintiDoc — 45 secondes

Action : montrer la page d'accueil et nommer les deux modes, RAG contrôlé puis Agent expérimental.

Résultat attendu : le mode sélectionné est RAG contrôlé et le document sélectionné est `attention.pdf`.

Référence à montrer : le sélecteur de document et le choix de mode.

## 2. Consulter l'article — 45 secondes

Action : ouvrir la page Documents et parcourir les figures.

Résultat attendu : trois figures validées sont visibles, notamment `figure_2_left_page_4`. Table 1 et Table 3 sont validées. Table 2 porte le statut `REVIEW_REQUIRED`.

Référence à montrer : les identifiants de figures et le statut de Table 2.

## 3. Question factuelle sur un tableau — 1 minute

Action : revenir aux Questions, laisser le mode RAG, et demander : « Quel est le BLEU du modèle base ? »

Résultat attendu : statut `VERIFIEE`, valeur `25.8`, source Table 3, page 9.

Référence à montrer : la citation et son statut de vérification. Alternative également contrôlée : « What is the per-layer complexity of self-attention ? », dont la valeur validée est `O(n^{2} · d)` dans Table 1.

## 4. Question sur la figure 2 gauche — 1 minute

Action : demander : « Comment V rejoint-il le MatMul supérieur ? »

Résultat attendu : V rejoint le MatMul supérieur par une branche séparée. La source est `figure_2_left_page_4`. La réponse ne fait pas arriver V sur SoftMax.

Référence à montrer : la figure affichée dans Documents et la citation de la relation.

## 5. Question composite — 1 minute

Action : demander : « Quel est le BLEU du modèle base et comment V rejoint-il le MatMul supérieur ? »

Résultat attendu : statut global `VERIFIEE`, avec deux sous-demandes vérifiées. La réponse contient `25.8` et le MatMul supérieur.

Référence à montrer : la liste des sous-demandes et leurs statuts.

## 6. Refuser une information absente — 45 secondes

Action : demander : « Quelle est la température d'huile du compresseur ? »

Résultat attendu : statut `INSUFFICIENT_EVIDENCE`, aucune citation, et une phrase indiquant que l'information est absente. Aucune valeur numérique ne doit être inventée.

Référence à montrer : le statut et l'absence de source. Le contrôle du 30 novembre a retourné cette réponse en 5,436 s.

## 7. Charger un PDF synthétique — 1 minute

Action : préparer un PDF d'une page contenant seulement la phrase « Le code de la pompe P-17 est AX-440. » Le déposer dans Documents, puis cliquer sur **Indexer le texte**.

Résultat attendu : l'état passe à `TEXTE_INDEXE`. Le document devient sélectionnable. Les cinq compteurs de l'article restent 25, 24, 3, 3 et 7.

Référence à montrer : la fiche du nouveau document et la page Technique.

## 8. Interroger ce PDF — 45 secondes

Action : sélectionner le nouveau document et demander : « Quel est le code de la pompe P-17 ? »

Résultat attendu : la réponse recopie `AX-440`, cite la page 1 de ce PDF et rappelle que ses tableaux et ses figures ne sont pas validés.

Référence à montrer : le nom du fichier dans la citation. Pour conclure l'isolation, demander le BLEU du modèle de base sur ce même PDF : l'information doit être déclarée absente, sans reprendre `25.8`.

## 9. Montrer l'agent et ses limites — 1 minute

Action : revenir à `attention.pdf`. Le choix Agent réapparaît. Poser : « What is the serial number of the equipment? »

Résultat attendu : le mode exécuté reste `agent`. Sur le contrôle du 30 novembre, aucun outil n'a été appelé et le statut était `ERREUR`, avec le message « Aucun fait n'est établi. » Expliquer que ce mode est conservé comme expérimentation et que le RAG reste le mode fiable.

Référence à montrer : le mode exécuté, l'avertissement et l'absence d'outil. Signaler aussi que l'agent est masqué pour le PDF synthétique.

## Fermeture

Rappeler les trois limites visibles pendant la démonstration : Table 2 n'est pas une source structurée, un PDF ajouté n'a que son texte, et l'agent peut échouer sans que le RAG réponde à sa place.
