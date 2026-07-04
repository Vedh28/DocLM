from __future__ import annotations


class MonitoringService:
    def __init__(self) -> None:
        self.request_logs: list[dict[str, object]] = []
        self.usage_events: list[dict[str, object]] = []

    def log_request(self, payload: dict[str, object]) -> None:
        self.request_logs.append(payload)

    def record_usage(self, payload: dict[str, object]) -> None:
        self.usage_events.append(payload)

