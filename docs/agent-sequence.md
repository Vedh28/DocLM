# LangGraph Agent Sequence

```mermaid
sequenceDiagram
  participant U as User
  participant API as FastAPI
  participant G as LangGraph Agent
  participant P as Provider
  participant RAG as ChromaDB
  participant T as Tools

  U->>API: Send chat message
  API->>G: Build AgentState
  G->>P: Planner request
  P-->>G: Execution plan
  G->>RAG: Retrieve evidence if needed
  G->>T: Execute tools if needed
  G->>P: Response generation request
  P-->>G: Final answer
  G->>P: Reflection request
  P-->>G: Completeness verdict
  G-->>API: Final AgentState
  API-->>U: Stream or return answer
```

