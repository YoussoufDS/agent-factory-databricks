"""Traces MLflow, exécution en parallèle et progression."""

from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import nullcontext

from pydantic import BaseModel

_mlflow = None


def activer(experience: str, nom: str):
    """Une panne de suivi n'empêche pas le contrôle."""
    global _mlflow
    try:
        import mlflow

        if experience:
            mlflow.set_experiment(experience)
        mlflow.langchain.autolog()
        mlflow.start_run(run_name=nom)
        _mlflow = mlflow
    except Exception as erreur:
        print(f"Suivi MLflow désactivé : {erreur}", flush=True)
    return _mlflow


def etape(nom: str):
    """Ouvre une trace nommée, par exemple « ATT-07 »."""
    return _mlflow.start_span(name=nom) if _mlflow else nullcontext()


def en_parallele(titre: str, elements: Iterable, action: Callable, nom: Callable, ouvriers: int = 4) -> list:
    """Traite chaque élément dans son propre fil, donc dans sa propre trace. L'ordre est conservé.

    Peu d'ouvriers : au-delà, on atteint surtout le quota par minute des modèles.
    """
    elements = list(elements)
    resultats = [None] * len(elements)

    def traiter(i: int):
        with etape(nom(elements[i])) as trace:
            resultat = action(elements[i])
            if trace is not None:
                # Question et résultat visibles directement dans la liste des traces.
                trace.set_inputs(elements[i])
                trace.set_outputs(resultat.model_dump() if isinstance(resultat, BaseModel) else resultat)
            return resultat

    with ThreadPoolExecutor(max_workers=ouvriers) as fils:
        taches = {fils.submit(traiter, i): i for i in range(len(elements))}
        for fait, tache in enumerate(as_completed(taches), 1):
            i = taches[tache]
            resultats[i] = tache.result()
            print(f"{titre} : {fait} / {len(elements)} ({nom(elements[i])})", flush=True)
    return resultats
