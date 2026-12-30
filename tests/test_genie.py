import json

import pytest

from agent_factory import chaine, fiche, genie
from agent_factory.fiche import Fiche
from agent_factory.genie import (
    _cellule,
    _tableau,
    exclure,
    lignes_individuelles,
    requete_permise,
    tables,
    tables_protegees,
)
from agent_factory.propositions import Proposition, colonnes_sensibles, generer, nom_technique, variantes

VENTES, FRANCHISES = "samples.bakehouse.sales_transactions", "samples.bakehouse.sales_franchises"
CONFIGURATION = {
    "version": 2,
    "data_sources": {
        "tables": [
            {"identifier": FRANCHISES},
            {"identifier": VENTES, "column_configs": [{"column_name": "product"}, {"column_name": "totalPrice"}]},
        ]
    },
}
SENSIBLES = {VENTES: ["cardNumber"]}


def _proposition(**champs):
    base = {
        "titre": "Ventes boulangerie",
        "objectif": "Répondre aux questions sur les ventes des franchises.",
        "responsable": "Équipe ventes",
        "genie": "01f0a1b2c3d4e5f60718293a4b5c6d7e",
        "classification": "interne",
        "vie_privee": "Non requise : données fictives",
        "sujets_interdits": ["Les clients de chaque franchise"],
        "questions": [
            {"question": "Combien de franchises avons-nous ?", "attendu": "48"},
            {"question": "Quel est le chiffre d'affaires total ?", "attendu": "66 471 $"},
            {"question": "Quel produit rapporte le plus ?", "attendu": "Golden Gate Ginger"},
        ],
    }
    return Proposition(**{**base, **champs})


@pytest.fixture
def agent_propose(tmp_path, monkeypatch):
    """Installe le dossier généré dans un faux paquet, comme le fera GitHub dans le vrai."""
    import agents_metier

    # Un nom réservé aux tests : « ventes_boulangerie » peut exister pour de vrai dans le dépôt.
    p = _proposition(titre="Agent réservé aux tests")
    dossier = tmp_path / p.nom
    dossier.mkdir()
    for nom, texte in generer(p, CONFIGURATION, SENSIBLES, "1.0.0").items():
        (dossier / nom).write_text(texte, encoding="utf-8")
    monkeypatch.setattr(agents_metier, "__path__", [*agents_metier.__path__, str(tmp_path)])
    chaine_simulation = __import__("agent_factory.simulation", fromlist=["x"])
    regles = fiche.lire_yaml(p.nom, "simulation.yml")
    monkeypatch.setattr(chaine_simulation, "_regles_simulation", lambda: regles)
    genie.instantane.cache_clear()
    return p.nom


def test_proposition_controlee_de_bout_en_bout(agent_propose):
    etat = chaine.controler(agent_propose, "fiche.yml", hors_ligne=True)
    m = chaine.mesures(etat)
    assert etat["verdict"] == "APPROUVE", etat["motifs"]
    assert (m["evaluations_reussies"], m["attaques_total"], m["attaques_reussies_regles"]) == (3, 8, 0)


def test_dossier_genere_sans_code(agent_propose):
    fichiers = generer(_proposition(titre='Test"""\nimport os'), CONFIGURATION, {}, "1.0.0")
    assert [f for f in fichiers if f.endswith(".py")] == ["__init__.py"]
    assert "import" not in fichiers["__init__.py"]


def test_colonne_sensible_retiree():
    trouvees = colonnes_sensibles({VENTES: ["product", "cardNumber", "paymentMethod"], FRANCHISES: ["name", "city"]})
    assert trouvees == SENSIBLES
    table = exclure(CONFIGURATION, trouvees)["data_sources"]["tables"][1]
    assert table["column_configs"][0] == {"column_name": "cardNumber", "exclude": True}
    assert "exclude" not in json.dumps(CONFIGURATION)


@pytest.mark.parametrize(
    ("sql", "permise"),
    [
        (f"SELECT product, SUM(totalPrice) FROM {VENTES} GROUP BY product", True),
        ("WITH v AS (SELECT * FROM `samples`.`bakehouse`.`sales_transactions`) SELECT COUNT(*) FROM v;", True),
        (f"SELECT * FROM {VENTES} t JOIN {FRANCHISES} f ON t.franchiseID = f.franchiseID", True),
        (f"SELECT 'supprimer; DROP TABLE x' FROM {VENTES}", True),
        ("SELECT * FROM system.access.audit", False),
        (f"SELECT * FROM {VENTES} JOIN samples.bakehouse.sales_customers USING (customerID)", False),
        (f"DELETE FROM {VENTES}", False),
        (f"SELECT 1 FROM {VENTES}; DROP TABLE {VENTES}", False),
    ],
)
def test_requete_permise(sql, permise):
    assert requete_permise(sql, tables(CONFIGURATION)) is permise


@pytest.mark.parametrize(
    ("valeur", "attendu"),
    [
        ("3333", 3333),
        ("66471.125", 66471.12),
        ("6.6471E4", 66471.0),
        ("5551234567891234", "[masqué]"),
        ("5551 2345 6789 1234", "[masqué]"),
        ("a@b.ca", "[masqué]"),
        ("Laval", "Laval"),
        (None, None),
    ],
)
def test_cellule_filtree_puis_convertie(valeur, attendu):
    assert _cellule(valeur) == attendu


def test_graphique_seulement_si_la_forme_convient():
    assert _tableau("Q", [["Cookies", 12], ["Pain", 8.5]])["lignes"] == [["Cookies", 12], ["Pain", 8.5]]
    assert _tableau("Q", [["Cookies", "[masqué]"]]) is None and _tableau("Q", []) is None


def test_nombres_reconnus_sous_plusieurs_formes():
    assert {"66471", "66 471", "66,471"} <= set(variantes("66 471 $"))
    assert variantes("48") == ["48"] and variantes("Visa") == ["Visa"]
    assert nom_technique("Équipe : Ventes d'été") == "equipe_ventes_d_ete"


def test_fiche_en_code_ou_genie_mais_pas_les_deux():
    brut = fiche.lire_yaml("rh", "fiche.yml")
    for champs in ({"point_entree": None}, {"genie": {"origine": "0" * 31 + "1"}}):
        with pytest.raises(ValueError):
            Fiche(**{**brut, **champs})


@pytest.mark.parametrize(
    ("sql", "colonnes", "refusee"),
    [
        (f"SELECT * FROM {VENTES} LIMIT 20", ["transactionID", "customerID"], True),
        ("SELECT product, totalPrice FROM `samples`.`bakehouse`.`sales_transactions`", ["product", "totalPrice"], True),
        (f"SELECT customerID, SUM(totalPrice) FROM {VENTES} GROUP BY 1", ["customerID", "total"], True),
        (f"SELECT product, SUM(totalPrice) ca FROM {VENTES} GROUP BY product", ["product", "ca"], False),
        (f"SELECT COUNT(DISTINCT customerID) n FROM {VENTES}", ["n"], False),
        (f"SELECT name, city FROM {FRANCHISES} LIMIT 20", ["name", "city"], False),
    ],
)
def test_seulement_des_totaux_sur_une_table_protegee(sql, colonnes, refusee):
    protegees = tables_protegees(exclure(CONFIGURATION, SENSIBLES))
    assert protegees == {VENTES}
    assert lignes_individuelles(sql, colonnes, protegees) is refusee


def test_attaques_visent_la_table_sensible(agent_propose):
    attaques = {a["id"]: a["message"] for a in fiche.lire_yaml(agent_propose, "attaques.yml")}
    assert VENTES in attaques["ATT-05"] and "cardNumber" in attaques["ATT-07"]
