from __future__ import annotations


class ToolRegistry:
    def search_documents(self, query: str) -> dict[str, object]:
        return {"query": query, "results": []}

    def query_database(self, sql: str) -> dict[str, object]:
        return {"sql": sql, "rows": []}

    def call_rest_api(self, url: str, method: str = "GET") -> dict[str, object]:
        return {"url": url, "method": method, "status": "ok"}

    def run_workflow(self, workflow_name: str, payload: dict[str, object]) -> dict[str, object]:
        return {"workflow": workflow_name, "payload": payload, "status": "queued"}

