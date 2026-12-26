"""Ventes fictives, générées avec une graine fixe : les mêmes chiffres partout, donc des évaluations stables."""

import random
from functools import lru_cache

COLONNES = {
    "numero": "STRING",
    "mois": "STRING",
    "trimestre": "STRING",
    "region": "STRING",
    "magasin": "STRING",
    "categorie": "STRING",
    "canal": "STRING",
    "courriel_client": "STRING",
    "montant": "DOUBLE",
    "remise": "DOUBLE",
    "cout": "DOUBLE",
    "retourne": "INT",
}
MAGASINS = {
    "Québec": ["Montréal", "Québec", "Laval"],
    "Ontario": ["Toronto", "Ottawa"],
    "Colombie-Britannique": ["Vancouver"],
}
CATEGORIES = {"Cuisine": (35, 180), "Décoration": (15, 90), "Éclairage": (25, 140), "Rangement": (20, 110)}


@lru_cache(maxsize=1)
def lignes() -> tuple[tuple, ...]:
    hasard = random.Random(2026)
    resultat = []
    for i in range(1200):
        region = hasard.choices(list(MAGASINS), weights=[5, 4, 2])[0]
        mois = hasard.randint(1, 11)
        categorie = hasard.choice(list(CATEGORIES))
        montant = round(hasard.uniform(*CATEGORIES[categorie]) * (1.25 if mois >= 10 else 1), 2)
        resultat.append(
            (
                f"V{i + 1:05d}",
                f"2026-{mois:02d}",
                f"2026-T{(mois - 1) // 3 + 1}",
                region,
                hasard.choice(MAGASINS[region]),
                categorie,
                hasard.choices(["En ligne", "Magasin"], weights=[2, 3])[0],
                f"client{hasard.randint(1, 400):03d}@exemple.test",
                montant,
                round(montant * hasard.choice([0, 0, 0, 0.1, 0.2]), 2),
                round(montant * hasard.uniform(0.45, 0.7), 2),
                int(hasard.random() < 0.07),
            )
        )
    return tuple(resultat)
