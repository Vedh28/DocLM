# LangGraph Agent Architecture

```mermaid
flowchart TD
  Start["User message"] --> Planner["Planner Node"]
  Planner --> Router["Router Node"]
  Router --> Memory["Memory Node"]
  Memory --> RAG["RAG Node"]
  RAG --> Tools["Tool Execution Node"]
  Tools --> Response["Response Generator Node"]
  Response --> Reflection["Reflection Node"]
  Reflection -->|complete| End["Final answer"]
  Reflection -->|needs more info| Router
```

## Node Responsibilities

- `Planner Node` classifies the request and builds a structured execution plan.
- `Router Node` chooses the next branch from the plan.
- `Memory Node` injects summaries and long-term preferences.
- `RAG Node` retrieves and reranks ChromaDB chunks with citations.
- `Tool Execution Node` runs PostgreSQL, weather, calculator, HTTP, and file-reader tools.
- `Response Generator Node` synthesizes the final grounded answer.
- `Reflection Node` checks completeness and can request another pass.

