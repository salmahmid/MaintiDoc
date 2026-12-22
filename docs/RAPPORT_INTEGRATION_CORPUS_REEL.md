# Intégration d'un corpus réel — 4 décembre 2026

Aucun PDF n'a été téléchargé. Aucun document n'a été ingéré. Les cinq index historiques restent à 25, 24, 3, 3 et 7. La collection séparée `data_maintidoc_documents_texte` compte 0 vecteur. Le disque libre mesuré après les tests est de **2,1 Gio** sur 228 Gio, soit 99 %. Aucun modèle lourd n'a été lancé. Aucun commit.

Le catalogue lu par le code est `data/corpus/candidats.json`. `peut_ingerer` renvoie `ingerer: false` pour chaque entrée avec 2,1 Gio libres.

## 1. Documents candidats trouvés

Les tailles STÜBBE sont celles affichées sur la page du fabricant. L'URL directe du fichier n'était pas dans cette page : seul le nom de fichier est connu. Les vannes et les capteurs de la même page sont hors des deux familles et ne sont pas catalogués.

| Identifiant | Famille | Fabricant et modèle | Titre | Version / date | Langue | URL | Taille indiquée | Utilité |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| stuebbe-shb | Pompe centrifuge | STÜBBE SHB | Plastic spiral cased centrifugal pump | non lue dans un fichier | en | https://stuebbe.com/en/service/operating-maintenance-manuals | 3,03 Mo | Manuel d'utilisation et de maintenance |
| stuebbe-shm | Pompe centrifuge | STÜBBE SHM | Magnetically driven spiral cased centrifugal pump | non lue | en | même page | 1,85 Mo | idem |
| stuebbe-etlb | Pompe centrifuge | STÜBBE ETLB-S | Vertical sump pump | non lue | en | même page | 3,83 Mo | idem |
| stuebbe-bx | Pompe centrifuge | STÜBBE BX | Chemical close-coupled pump, DIN EN ISO 2858 | non lue | en | même page | 3,84 Mo | idem |
| stuebbe-be | Pompe centrifuge | STÜBBE BE | Chemical centrifugal plastic pump | non lue | en | même page | 2,82 Mo | idem |
| stuebbe-vcx | Pompe centrifuge | STÜBBE VCX | Vertical centrifugal chemical pump | non lue | en | même page | 2,17 Mo | idem |
| stuebbe-mbx | Pompe centrifuge | STÜBBE MBX | Chemical close-coupled pump with magnetic coupling | non lue | en | même page | 7,36 Mo | idem |
| fb-fbcn-miroir | Pompe centrifuge | FB Bombas FBCN | Manual técnico FBCN | README du miroir : MTEC-01/01, 450 Ko. Page fabricant : MTEC-03/00, 15 pages, 460 Ko | pt | https://www.fbbombas.com.br/manuais-tecnicos/fbcn | 460 Ko / 450 Ko | Manuel de pompe centrifuge normalisée |
| fb-fbe-hors-famille | Hors périmètre | FB Bombas FBE | Pompe à engrenages externes | MTEC-01/01 dans le README | pt | https://www.fbbombas.com.br/manuais-tecnicos | 932 Ko dans le README | Pompe volumétrique, hors familles retenues |
| grundfos-guide | Pompe, modèle non identifié | Grundfos | Guide pour trouver les manuels | absente | en | https://www.grundfos.com/in/support/how-to-guides/how-to-find-installation-and-operation-manuals-online.html | absente | La page cite CR, Hydro MPC, NK/NKG et TP sans fichier ni licence |
| tcf-im-995 | Ventilateur industriel | Twin City Fan, série couverte par IM-995 | Installation, operation and maintenance | IM-995, titre daté May 2026 | en | https://tcf.com/wp-content/uploads/2018/06/Centrifugal-Fans-IM-995.pdf | non mesurée, fichier non conservé | Manuel de ventilateurs centrifuges |
| aerovent-im-140 | Ventilateur industriel | Aerovent, série couverte par IM-140 | Centrifugal fans | IM-140, pris dans le nom du fichier | en | https://www.aerovent.com/wp-content/uploads/sites/2/2022/04/Centrifugal-Fans-IM-140.pdf | non mesurée, fichier non conservé | idem |
| tm-5-2044 | Pompe centrifuge | War Department, Novo KH 2 | TM 5-2044, 166 GPM at 25 foot head | mai 1946 | en | https://commons.wikimedia.org/wiki/File:TM_5-2044_Pump,_Centrifugal,_Gasoline_Engine_Driven,_Base_Mounted,_2_Inch_Discharge,_166_GPM_At_25_Foot_Head,_Novo,_Model_KH_2,_With_Novo_Model_CA_33_Engine_1946_(IA_TM5-2044).pdf | 11,22 Mo, 65 pages, numérisation | Manuel militaire historique. Un seul document, pas un corpus de 30 à 50 manuels industriels |

Le fichier FBCN du miroir est cité ici : https://github.com/fb-bombas/fb-bombas-technical-manuals/blob/main/manuals/FBCN-manual-tecnico-pt.pdf. Le fichier Internet Archive de TM 5-2044 est https://archive.org/download/TM5-2044/TM5-2044.pdf. Ces deux URL n'ont pas été téléchargées.

## 2. Licences vérifiées

| Source | Ce qui a été lu | Décision |
| --- | --- | --- |
| STÜBBE | La page dit que les PDF sont librement disponibles. Elle n'énonce pas de droit de copie, d'extraction ou d'indexation. | `AUTORISATION_A_CONFIRMER` pour les sept manuels |
| FB Bombas, page fabricant | Téléchargement gratuit annoncé, sans formulaire. Aucune mention Creative Commons dans le texte récupéré. | La licence CC n'est pas confirmée par le fabricant |
| FB Bombas, `LICENSE` du miroir GitHub | CC BY-ND 4.0. Le partage du fichier non modifié est décrit. Les demandes au-delà de ce cadre, dont l'adaptation, renvoient à comercial@fbbombas.com.br | L'extraction et l'indexation ne sont pas accordées par ce texte |
| FB Bombas, README du miroir | Le README demande un accord pour extraire ou adapter. Il annonce aussi un code et une taille différents de la page fabricant | `AUTORISATION_A_CONFIRMER`, et conflit de version non résolu |
| Grundfos | Guide de navigation. Aucun manuel ouvert, aucune licence lue | `AUTORISATION_A_CONFIRMER` |
| Twin City IM-995 et Aerovent IM-140 | Mention lue en fin de document : ©2017 – 2026 Twin City Fan Companies, Ltd. Aucune licence de réutilisation lue | `AUTORISATION_A_CONFIRMER` |
| Wikimedia, TM 5-2044 | Notice PD-USGov : œuvre du gouvernement fédéral des États-Unis, 17 USC § 105, libre de restrictions connues selon la page | Droit constaté. Ingestion non exécutée |

## 3. Documents intégrés

Aucun. `data/corpus/inventaire.json` reste à zéro document réel. Le test `CANDIDATS_CORPUS_OK` vérifie qu'aucune fiche n'est ingérable avec 2,1 Gio libres.

TM 5-2044 a les quatre opérations marquées `permis` dans le catalogue, parce que la notice Wikimedia constate un domaine public aux États-Unis. `peut_ingerer` le refuse quand même : l'espace libre est sous le seuil de 8 Gio, le fichier n'est pas dans le dépôt, le PDF est une numérisation et Tesseract est absent. Le chargement d'un modèle d'embedding n'a pas été lancé.

## 4. Fonctionnalités ajoutées

- Catalogue des candidats et décision `peut_ingerer`, qui ne propose jamais une collection historique.
- Rattachement d'un équipement `EQ-DEMO-` à des empreintes. Le lien est refusé si le document n'est pas autorisé à l'indexation, et l'appel n'écrit aucun vecteur.
- Test d'intégration fictif qui enchaîne le refus d'indexation, la contradiction de sources, la photo non validée, le ticket sans jeton, l'action `pilotage_machine` et le refus FastAPI d'un champ `mode`.

Le graphe LangGraph reste une démonstration sur `ServeurSimulation`. Ce n'est pas un serveur MCP.

## 5. Tests exécutés

| Test | Résultat |
| --- | --- |
| `tests/test_candidats_corpus.py` | `CANDIDATS_CORPUS_OK` |
| `tests/test_integration_fictive.py` | `INTEGRATION_FICTIVE_OK` |
| `tests/test_preparation_corpus.py` | `PREPARATION_CORPUS_OK` |
| `tests/test_controles_securite.py` | `CONTROLES_SECURITE_OK` |
| `tests/test_registre_corpus.py` | `REGISTRE_CORPUS_OK` |
| `tests/test_fusion_preuve.py` | `FUSION_PREUVE_OK` |
| `tests/test_tickets_simulation.py` | `TICKETS_SIMULATION_OK` |
| `tests/test_api_fastapi.py` | `API_FASTAPI_OK` |
| `tests/test_protocoles_validation.py` | `PROTOCOLES_VALIDATION_OK` |

`tests/test_etat_final.py` n'a pas été relancé : il charge le service et peut appeler le modèle. Streamlit a répondu `ok` sur `127.0.0.1:8501`. FastAPI MaintiDoc n'écoute pas. Le port 8000 est occupé par Docker, processus 30976, laissé intact.

Aucun score de VLM, de reranking sur jugements réels, ni de fine-tuning n'a été produit.

## 6. Fichiers

Créés : `src/candidats_corpus.py`, `data/corpus/candidats.json`, `tests/test_candidats_corpus.py`, `tests/test_integration_fictive.py`, ce rapport.

Modifié : `src/registre_corpus.py`, avec `RattachementEquipement` et `rattacher_equipement`.

## 7. Disque

2,1 Gio libres, 178 Gio utilisés, 228 Gio, 99 %. Mémoire : 4 063 pages libres au moment de la mesure. Le seuil de 8 Gio pour BGE-M3, Qdrant ou un OCR n'est pas atteint.

## 8. Index

| Table | Vecteurs |
| --- | ---: |
| `data_chunks` | 25 |
| `data_maintidoc_table_embeddings` | 24 |
| `data_maintidoc_image_embeddings` | 3 |
| `data_maintidoc_figure_text_embeddings` | 3 |
| `data_maintidoc_figure_description_embeddings` | 7 |
| `data_maintidoc_documents_texte` | 0 |

## 9. Livrables encore incomplets

L1.1 reste bloqué : le corpus autorisé compte zéro document, loin de 30 à 50. L'OCR, BGE-M3, Qdrant, le VLM sur photo réelle, les jugements nDCG, le serveur MCP et le bot restent dépendants de ressources ou d'autorisations absentes. L'application n'est pas terminée.

## 10. Décisions qui restent nécessaires

1. Confirmer par écrit, auprès de STÜBBE, FB Bombas, Grundfos, Twin City Fan et Aerovent, le droit de conserver, extraire et indexer chaque manuel. Le texte CC BY-ND du miroir GitHub ne suffit pas.
2. Décider si TM 5-2044 doit être le premier document réel après libération du disque et présence d'un OCR, sachant qu'il s'agit d'un manuel militaire de 1946.
3. Libérer le disque jusqu'à 8 Gio sans effacer les fichiers d'échange, les modèles utilisés, les volumes Docker ni des données personnelles.
4. Déposer une photographie d'équipement autorisée avant tout appel VLM.
5. Autoriser séparément l'installation de `mcp` et fournir un jeton de bot hors du dépôt.
