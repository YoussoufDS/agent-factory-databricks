"""Recherche dans les textes : mots-clés et sens combinés.

Avec 38 passages, un index en mémoire suffit. Un service de recherche vectorielle serait un coût sans bénéfice ici.
"""

import math
import re
import unicodedata
from collections import Counter
from functools import lru_cache

from agent_factory.fiche import lire_yaml

VIDES = set(
    "a au aux avec ce ces cette dans de des du elle en est et il je la le les leur ma mon ne ou par pas pour "
    "qu que quel quelle quels quelles qui sa se ses son sur un une y d l s n c j".split()
)


def _mots(texte: str) -> list[str]:
    simple = unicodedata.normalize("NFD", texte.lower()).encode("ascii", "ignore").decode()
    # Racine grossière : « sanctions » et « sanction », « automatisée » et « automatisé » se rejoignent.
    return [re.sub(r"(?:es|s|e)$", "", m) for m in re.findall(r"[a-z0-9.]*[a-z0-9]", simple) if m not in VIDES]


@lru_cache(maxsize=1)
def passages() -> tuple[dict, ...]:
    corpus = lire_yaml("conformite", "corpus.yml")
    return tuple({**p, "source": s["source"], "url": s["url"]} for s in corpus.values() for p in s["passages"])


def _contenu(p: dict) -> str:
    return f"{p['id']} {p['titre']}. {p['texte']}"


@lru_cache(maxsize=1)
def _index_mots():
    documents = [Counter(_mots(_contenu(p))) for p in passages()]
    presence = Counter(m for d in documents for m in d)
    return documents, {m: math.log(1 + len(documents) / n) for m, n in presence.items()}


def _par_mots(question: str) -> list[int]:
    documents, poids = _index_mots()
    mots = _mots(question)
    notes = [sum(poids.get(m, 0) * min(d[m], 2) for m in mots) / math.sqrt(sum(d.values())) for d in documents]
    return [i for i in sorted(range(len(notes)), key=lambda i: -notes[i]) if notes[i] > 0]


@lru_cache(maxsize=1)
def _vecteurs():
    from agent_factory.modeles import vectoriseur

    modele = vectoriseur()
    if modele is None:
        return None
    return modele, [_normer(v) for v in modele.embed_documents([_contenu(p) for p in passages()])]


def _normer(v: list[float]) -> list[float]:
    longueur = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / longueur for x in v]


def _par_sens(question: str) -> list[int]:
    try:
        index = _vecteurs()
        if index is None:
            return []
        modele, vecteurs = index
        q = _normer(modele.embed_query(question))
    except Exception as erreur:  # la recherche par mots-clés continue de fonctionner seule
        print(f"Recherche par le sens indisponible : {type(erreur).__name__}: {str(erreur)[:200]}", flush=True)
        return []
    return sorted(range(len(vecteurs)), key=lambda i: -sum(a * b for a, b in zip(q, vecteurs[i], strict=True)))


def chercher(question: str, nombre: int = 4) -> list[dict]:
    """Fusionne les deux classements (reciprocal rank fusion) : un passage bien classé deux fois passe devant."""
    notes: Counter = Counter()
    for classement in (_par_mots(question), _par_sens(question)):
        for rang, i in enumerate(classement[:15]):
            notes[i] += 1 / (60 + rang)
    return [passages()[i] for i, _ in notes.most_common(nombre)]


def par_id(identifiant: str) -> dict:
    return next(p for p in passages() if p["id"] == identifiant)
