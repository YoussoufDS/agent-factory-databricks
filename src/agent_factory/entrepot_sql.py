"""Accès au SQL warehouse, pour ce qui tourne hors de Spark : le portail et GitHub Actions."""

from functools import lru_cache


@lru_cache(maxsize=1)
def client_et_entrepot():
    from databricks.sdk import WorkspaceClient

    client = WorkspaceClient()
    entrepots = list(client.warehouses.list())
    if not entrepots:
        raise PermissionError("Aucun SQL warehouse accessible à cette identité")
    return client, entrepots[0].id


def executer(sql: str, parametres: dict | None = None) -> list[tuple]:
    """Les valeurs passent toujours en paramètres, jamais dans le texte de la requête."""
    from databricks.sdk.service.sql import StatementParameterListItem, StatementState

    client, entrepot = client_et_entrepot()
    retour = client.statement_execution.execute_statement(
        statement=sql,
        warehouse_id=entrepot,
        parameters=[StatementParameterListItem(name=k, value=str(v)) for k, v in (parametres or {}).items()],
        wait_timeout="50s",
    )
    if not retour.status or retour.status.state != StatementState.SUCCEEDED:
        raise RuntimeError(f"Requête non aboutie : {retour.status}")
    return [tuple(x) for x in ((retour.result.data_array if retour.result else None) or [])]
