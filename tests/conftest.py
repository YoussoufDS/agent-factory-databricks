import pytest


@pytest.fixture(autouse=True)
def hors_ligne(monkeypatch):
    """Aucun test n'appelle Databricks, même quand le workflow fournit de vrais identifiants."""
    monkeypatch.setenv("AGENT_FACTORY_SIMULE", "1")
