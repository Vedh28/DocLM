# AI Agent Platform

Production-ready full-stack AI Agent Platform with FastAPI, Next.js, PostgreSQL, ChromaDB, LangChain, and LangGraph.

## What this repo includes

- JWT authentication with signup, login, refresh, and profiles
- Multi-session chat with streamed responses and persisted history
- Tool calling for documents, PostgreSQL, REST APIs, and business workflows
- RAG ingestion for PDF, DOCX, and TXT uploads
- Admin dashboard foundations for users, documents, agent config, and analytics
- Multi-provider LLM layer for OpenAI, Gemini, Claude, and Ollama
- Memory and monitoring foundations
- Docker, Docker Compose, and Nginx deployment assets

## Quick start

1. Copy `.env.example` to `.env` and fill in secrets.
2. Start infrastructure:

```bash
docker compose up --build
```

3. Backend API: `http://localhost:8000`
4. Frontend app: `http://localhost:3000`

## LLM provider configuration

Set the provider keys and defaults in `.env`:

- `DEFAULT_LLM_PROVIDER` chooses between `openai`, `gemini`, `claude`, and `ollama`
- `OPENAI_API_KEY`, `GEMINI_API_KEY`, and `CLAUDE_API_KEY` enable cloud providers
- `*_BASE_URL`, `*_DEFAULT_MODEL`, `*_TIMEOUT_SECONDS`, and `*_MAX_RETRIES` tune provider behavior
- `*_TEMPERATURE`, `*_TOP_P`, and `*_MAX_TOKENS` control generation defaults
- `*_PROMPT_COST_PER_1K_TOKENS` and `*_COMPLETION_COST_PER_1K_TOKENS` power usage cost estimates

## Documentation

- [Architecture](./docs/architecture.md)
- [Database Schema](./docs/database-schema.md)
- [Folder Structure](./docs/folder-structure.md)
- [API Design](./docs/api-design.md)
- [Development Roadmap](./docs/roadmap.md)
- [Agent Architecture](./docs/agent-architecture.md)
- [Agent Sequence](./docs/agent-sequence.md)

## Project layout

- `backend/` FastAPI service
- `frontend/` Next.js web app
- `infra/` deployment configuration
- `docs/` platform design documents
