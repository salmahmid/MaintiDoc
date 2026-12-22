"""Préparation du corpus. Aucun manuel réel n'est déclaré ici.

Les fabricants sont des cibles de recherche, pas des documents possédés.
L'inventaire réel reste vide tant qu'une autorisation vérifiable n'est pas déposée.
"""

CRITERES_SELECTION = (
    "Manuel d'utilisation, de maintenance ou nomenclature du fabricant.",
    "Famille limitée aux pompes centrifuges ou aux ventilateurs industriels.",
    "Modèle et version lisibles sur la source.",
    "Langue identifiée.",
    "Licence ou droit d'indexation cité, pas seulement le nom du fichier.",
    "Fichier PDF dont l'empreinte SHA-256 sert d'identifiant.",
    "Exclusion de attention.pdf et des PDF synthétiques de test.",
)

CATEGORIES_DOCUMENTS = (
    "manuel_utilisation",
    "manuel_maintenance",
    "nomenclature_pieces",
    "notice_securite",
    "vue_eclatee",
)

CIBLES_RECHERCHE = (
    {"famille": "pompes_centrifuges", "fabricant": "KSB", "statut": "a_rechercher"},
    {"famille": "pompes_centrifuges", "fabricant": "Grundfos", "statut": "a_rechercher"},
    {"famille": "pompes_centrifuges", "fabricant": "Sulzer", "statut": "a_rechercher"},
    {"famille": "ventilateurs_industriels", "fabricant": "Ziehl-Abegg", "statut": "a_rechercher"},
    {"famille": "ventilateurs_industriels", "fabricant": "ebm-papst", "statut": "a_rechercher"},
    {"famille": "ventilateurs_industriels", "fabricant": "Systemair", "statut": "a_rechercher"},
)

EXCLUSIONS = ("attention.pdf", "pompe.pdf", "ventilateur.pdf", "notice-pompe.pdf", "notice-ventilateur.pdf")


def inventaire_vide() -> dict:
    """Inventaire sans document réel."""
    return {
        "schema": "maintidoc.corpus.1",
        "documents_reels": [],
        "photos": [],
        "effectif_reel": 0,
        "note": "Aucun document autorisé n'est déposé.",
    }


def document_eligible(nom: str) -> bool:
    """Un nom de fixture ou d'article scientifique n'est pas un manuel admissible."""
    return nom not in EXCLUSIONS
