# System Architecture

```mermaid
flowchart LR
  User[End User] --> Web[Next.js UI]
  Admin[Admin] --> Web
  Web --> API[FastAPI API Gateway]

  API --> Auth[Auth Module]
  API --> Chat[Chat Orchestrator]
  API --> RAG[RAG Pipeline]
  API --> Tools[Tool Registry]
  API --> AdminSvc[Admin Services]
  API --> Monitor[Monitoring]

  Chat --> LLM[LLM Provider Layer]
  LLM --> OpenAI[OpenAI]
  LLM --> Gemini[Gemini]
  LLM --> Claude[Claude]
  LLM --> Ollama[Ollama]

  RAG --> Pg[(PostgreSQL)]
  RAG --> Chroma[(ChromaDB)]
  Auth --> Pg
  Chat --> Pg
  Tools --> Pg
  AdminSvc --> Pg
  Monitor --> Pg
  Monitor --> Logs[(Request Logs)]
  API --> Workers[Background Jobs]
  Workers --> Chroma
  Workers --> Pg
```

## Core ideas

- Next.js handles UX, auth screens, chat, admin console, and analytics.
- FastAPI is the orchestration layer and owns business logic.
- PostgreSQL stores users, profiles, conversations, messages, documents, tool calls, workflows, memory, and usage metrics.
- ChromaDB stores document embeddings for semantic search.
- LangChain and LangGraph coordinate agent reasoning, tool execution, memory, and retrieval.
- Providers are swappable at runtime through saved agent configuration.

