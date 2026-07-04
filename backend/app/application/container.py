from __future__ import annotations

from app.infrastructure.tools import ToolRegistry
from app.services.agent_service import AgentService
from app.services.auth_service import AuthService
from app.services.chat_service import ChatService
from app.services.document_service import DocumentService
from app.services.monitoring_service import MonitoringService
from app.services.memory_service import MemoryService
from app.services.rag_service import RagService
from app.services.llm.provider_factory import ProviderFactory
from app.core.config import settings
from app.agents.graph import AgentDependencies, LangGraphAgent
from app.agents.tools import AgentToolExecutor


class Container:
    def __init__(self) -> None:
        self.tools = ToolRegistry()
        self.llm_factory = ProviderFactory(settings)
        self.monitoring = MonitoringService()
        self.memory = MemoryService()
        self.rag_service = RagService("./data/chroma")
        self.tool_executor = AgentToolExecutor(settings)
        self.agent_graph = LangGraphAgent(
            AgentDependencies(
                llm_factory=self.llm_factory,
                rag_service=self.rag_service,
                memory_service=self.memory,
                tool_executor=self.tool_executor,
                monitoring_service=self.monitoring,
            )
        )


container = Container()
