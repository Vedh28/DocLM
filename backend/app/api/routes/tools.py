from fastapi import APIRouter

from app.application.container import container

router = APIRouter()


@router.post("/query-db")
def query_database(payload: dict[str, object]) -> dict[str, object]:
    sql = str(payload.get("sql", ""))
    result = container.tools.query_database(sql)
    return {"tool": "query-db", "input": payload, "rows": result["rows"]}


@router.post("/call-api")
def call_external_api(payload: dict[str, object]) -> dict[str, object]:
    result = container.tools.call_rest_api(str(payload.get("url", "")), str(payload.get("method", "GET")))
    return {"tool": "call-api", "input": payload, "response": result}


@router.post("/run-workflow")
def run_workflow(payload: dict[str, object]) -> dict[str, object]:
    result = container.tools.run_workflow(str(payload.get("workflow_name", "default")), payload)
    return {"tool": "run-workflow", "input": payload, "status": result["status"]}
