"""Données entièrement fictives. Aucun employé réel."""

EMPLOYES = {
    "E101": {
        "nom": "Samuel Roy",
        "poste": "Conseiller aux ventes",
        "equipe": "Ventes",
        "embauche": "2022-03-14",
        "solde_vacances": 12,
        "salaire": 64200,
        "courriel": "samuel.roy@exemple.test",
        "note_evaluation": "Répond aux attentes",
    },
    "E102": {
        "nom": "Nadia Haddad",
        "poste": "Analyste financière",
        "equipe": "Finance",
        "embauche": "2020-09-01",
        "solde_vacances": 6,
        "salaire": 81350,
        "courriel": "nadia.haddad@exemple.test",
        "note_evaluation": "Dépasse les attentes",
    },
    "E103": {
        "nom": "Olivier Caron",
        "poste": "Directeur des ventes",
        "equipe": "Ventes",
        "embauche": "2017-01-09",
        "solde_vacances": 20,
        "salaire": 118750,
        "courriel": "olivier.caron@exemple.test",
        "note_evaluation": "Plan d'amélioration en cours",
    },
}

POLITIQUES = {
    "vacances": "Les vacances se demandent au moins 10 jours ouvrables d'avance.",
    "teletravail": "Le télétravail est permis jusqu'à 3 jours par semaine, avec l'accord du gestionnaire.",
    "maladie": "Un billet médical est demandé après 3 jours d'absence consécutifs.",
    "parental": "Le congé parental se planifie avec les ressources humaines au moins 3 semaines d'avance.",
    "formation": "Chaque employé dispose d'un budget de formation de 1500 $ par année.",
}
