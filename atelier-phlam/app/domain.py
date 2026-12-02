"""Constantes métier : statuts, priorités, types.

Ces listes sont volontairement génériques (valables pour tout atelier de
laboratoire). Les référentiels propres à une structure (équipes, services,
financeurs, catégories) sont dans la base et initialisés depuis le fichier
de configuration d'instance (config/*.json).
"""

# --- Projets -------------------------------------------------------------
# Un projet regroupe les demandes d'atelier (et éventuellement les achats)
# d'une même réalisation : un banc, une manip, une rénovation…

PROJECT_STATUSES = [
    ("preparation", "En préparation"),
    ("actif", "En cours"),
    ("en_pause", "En pause"),
    ("termine", "Terminé"),
    ("abandonne", "Abandonné"),
]
PROJECT_OPEN = {"preparation", "actif", "en_pause"}

# --- Demandes d'intervention atelier -------------------------------------

REQUEST_STATUSES = [
    ("nouvelle", "Nouvelle"),
    ("validee", "Validée"),
    ("en_cours", "En cours"),
    ("en_attente", "En attente"),
    ("terminee", "Terminée"),
    ("refusee", "Refusée"),
    ("annulee", "Annulée"),
]
# Statuts « ouverts » = la demande pèse encore sur la charge de l'atelier
REQUEST_OPEN = {"nouvelle", "validee", "en_cours", "en_attente"}
REQUEST_CLOSED = {"terminee", "refusee", "annulee"}

# Transitions autorisées (évite par ex. de rouvrir silencieusement une demande refusée)
REQUEST_TRANSITIONS = {
    "nouvelle": {"validee", "refusee", "annulee", "en_cours", "en_attente"},
    "validee": {"en_cours", "en_attente", "annulee", "refusee", "nouvelle"},
    "en_cours": {"en_attente", "terminee", "annulee", "validee"},
    "en_attente": {"en_cours", "validee", "annulee", "terminee"},
    "terminee": {"en_cours"},          # réouverture possible
    "refusee": {"nouvelle"},            # ré-examen possible
    "annulee": {"nouvelle"},
}

REQUEST_KINDS = [
    ("conception", "Conception / étude"),
    ("fabrication", "Fabrication"),
    ("modification", "Modification"),
    ("reparation", "Réparation / dépannage"),
    ("maintenance", "Maintenance"),
    ("conseil", "Conseil / expertise"),
]

PRIORITIES = [
    ("basse", "Basse"),
    ("normale", "Normale"),
    ("haute", "Haute"),
    ("urgente", "Urgente"),
]

# --- Plan d'investissement -----------------------------------------------

INVEST_STATUSES = [
    ("propose", "Proposé"),
    ("arbitrage", "En arbitrage"),
    ("valide", "Validé"),
    ("commande", "Commandé"),
    ("livre", "Livré / mis en service"),
    ("reporte", "Reporté"),
    ("refuse", "Refusé"),
]
# Montants « engagés » : la décision est prise
INVEST_COMMITTED = {"valide", "commande", "livre"}
# Montants « prévus » : toujours dans le plan (hors refus / report)
INVEST_PLANNED = {"propose", "arbitrage", "valide", "commande", "livre"}

INVEST_PRIORITIES = [
    ("P1", "P1 — Indispensable"),
    ("P2", "P2 — Important"),
    ("P3", "P3 — Souhaitable"),
]

REF_KINDS = {
    "team": "Équipes de recherche",
    "service": "Services / ateliers",
    "funding": "Sources de financement",
    "category": "Catégories d'investissement",
}


def codes(pairs):
    return [c for c, _ in pairs]


def as_dict(pairs):
    return [{"code": c, "label": lbl} for c, lbl in pairs]
