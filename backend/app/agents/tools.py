"""Agent tool execution layer."""

from __future__ import annotations

import ast
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import httpx
from sqlalchemy import text

from app.core.config import Settings
from app.infrastructure.db.session import engine


@dataclass(slots=True)
class WeatherRequest:
    location: str


class CalculatorVisitor(ast.NodeVisitor):
    """Safely evaluate arithmetic expressions."""

    allowed_nodes = (
        ast.Expression,
        ast.BinOp,
        ast.UnaryOp,
        ast.Add,
        ast.Sub,
        ast.Mult,
        ast.Div,
        ast.Pow,
        ast.Mod,
        ast.USub,
        ast.UAdd,
        ast.Constant,
        ast.Load,
        ast.Call,
        ast.Name,
    )
    allowed_functions = {"abs": abs, "round": round, "min": min, "max": max}

    def visit(self, node):  # type: ignore[override]
        if not isinstance(node, self.allowed_nodes):
            raise ValueError(f"Unsupported calculator syntax: {type(node).__name__}")
        return super().visit(node)

    def evaluate(self, expression: str) -> float:
        tree = ast.parse(expression, mode="eval")
        self.visit(tree)
        return float(self._eval(tree.body))

    def _eval(self, node):
        if isinstance(node, ast.Constant):
            if isinstance(node.value, (int, float)):
                return node.value
            raise ValueError("Only numeric constants are allowed")
        if isinstance(node, ast.BinOp):
            left = self._eval(node.left)
            right = self._eval(node.right)
            if isinstance(node.op, ast.Add):
                return left + right
            if isinstance(node.op, ast.Sub):
                return left - right
            if isinstance(node.op, ast.Mult):
                return left * right
            if isinstance(node.op, ast.Div):
                return left / right
            if isinstance(node.op, ast.Pow):
                return left**right
            if isinstance(node.op, ast.Mod):
                return left % right
        if isinstance(node, ast.UnaryOp):
            value = self._eval(node.operand)
            if isinstance(node.op, ast.UAdd):
                return +value
            if isinstance(node.op, ast.USub):
                return -value
        if isinstance(node, ast.Call):
            if not isinstance(node.func, ast.Name):
                raise ValueError("Only simple helper functions are allowed")
            function = self.allowed_functions.get(node.func.id)
            if function is None:
                raise ValueError(f"Function {node.func.id} is not allowed")
            arguments = [self._eval(argument) for argument in node.args]
            return function(*arguments)
        raise ValueError("Unsupported calculator expression")


class AgentToolExecutor:
    """Execute all agent tools in a testable, async-friendly way."""

    def __init__(self, settings: Settings, http_client_factory: type[httpx.AsyncClient] = httpx.AsyncClient) -> None:
        self.settings = settings
        self.http_client_factory = http_client_factory
        self.calculator = CalculatorVisitor()

    async def execute(self, tool_name: str, arguments: dict[str, Any]) -> Any:
        if tool_name == "postgres":
            return self.query_postgres(arguments.get("sql", ""))
        if tool_name == "weather":
            return await self.weather(arguments)
        if tool_name == "calculator":
            return self.calculate(arguments.get("expression", "0"))
        if tool_name == "http":
            return await self.call_http(arguments)
        if tool_name == "file_reader":
            return self.read_file(arguments.get("path", ""))
        raise ValueError(f"Unsupported tool: {tool_name}")

    def query_postgres(self, sql: str) -> dict[str, Any]:
        statement = sql.strip()
        if not statement.lower().startswith("select"):
            raise ValueError("Only SELECT queries are allowed")
        with engine.connect() as connection:
            rows = connection.execute(text(statement)).mappings().fetchmany(100)
            return {"rows": [dict(row) for row in rows], "row_count": len(rows)}

    async def weather(self, arguments: dict[str, Any]) -> dict[str, Any]:
        location = str(arguments.get("location", "")).strip()
        if not location:
            raise ValueError("location is required")
        async with self.http_client_factory(timeout=self.settings.weather_api_timeout_seconds) as client:
            geo = await client.get(
                f"{self.settings.weather_api_base_url}/v1/search",
                params={"name": location, "count": 1},
            )
            geo.raise_for_status()
            geo_payload = geo.json()
            candidates = geo_payload.get("results") or []
            if not candidates:
                return {"location": location, "forecast": None}
            candidate = candidates[0]
            lat = candidate["latitude"]
            lon = candidate["longitude"]
            forecast = await client.get(
                f"{self.settings.weather_api_base_url}/v1/forecast",
                params={"latitude": lat, "longitude": lon, "current": "temperature_2m,wind_speed_10m"},
            )
            forecast.raise_for_status()
            return {
                "location": candidate.get("name", location),
                "country": candidate.get("country"),
                "forecast": forecast.json(),
            }

    def calculate(self, expression: str) -> dict[str, Any]:
        value = self.calculator.evaluate(expression)
        return {"expression": expression, "result": value}

    async def call_http(self, arguments: dict[str, Any]) -> dict[str, Any]:
        url = str(arguments.get("url", ""))
        method = str(arguments.get("method", "GET")).upper()
        headers = dict(arguments.get("headers") or {})
        body = arguments.get("body")
        if not url:
            raise ValueError("url is required")
        parsed = urlparse(url)
        if parsed.scheme not in {"http", "https"}:
            raise ValueError("Only http and https URLs are allowed")
        async with self.http_client_factory(timeout=self.settings.tool_timeout_seconds) as client:
            response = await client.request(method, url, headers=headers, json=body if isinstance(body, (dict, list)) else None)
            response.raise_for_status()
            try:
                payload = response.json()
            except json.JSONDecodeError:
                payload = response.text
            return {"status_code": response.status_code, "payload": payload}

    def read_file(self, path: str) -> dict[str, Any]:
        file_path = Path(path).expanduser().resolve()
        if not file_path.exists():
            raise FileNotFoundError(path)
        content = file_path.read_text(encoding="utf-8", errors="ignore")
        return {"path": str(file_path), "content": content[:20000]}

