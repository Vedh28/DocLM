# Database Schema

```mermaid
erDiagram
  users ||--|| user_profiles : has
  users ||--o{ sessions : owns
  sessions ||--o{ messages : contains
  users ||--o{ documents : uploads
  documents ||--o{ document_chunks : splits
  users ||--o{ tool_executions : triggers
  users ||--o{ request_logs : produces
  users ||--o{ usage_events : generates
  users ||--o{ agent_configs : configures
  users ||--o{ memories : stores
  users ||--o{ workflows : executes

  users {
    uuid id PK
    string email UK
    string password_hash
    string role
    boolean is_active
    datetime created_at
    datetime updated_at
  }

  user_profiles {
    uuid id PK
    uuid user_id FK
    string full_name
    string avatar_url
    string company
    string timezone
    jsonb preferences
  }

  sessions {
    uuid id PK
    uuid user_id FK
    string title
    string provider
    string model
    jsonb metadata
  }

  messages {
    uuid id PK
    uuid session_id FK
    string role
    text content
    jsonb tool_calls
    boolean is_summary
  }

  documents {
    uuid id PK
    uuid user_id FK
    string filename
    string mime_type
    string storage_path
    string status
    jsonb metadata
  }

  document_chunks {
    uuid id PK
    uuid document_id FK
    int chunk_index
    text content
    string chroma_id
    jsonb metadata
  }

  agent_configs {
    uuid id PK
    uuid user_id FK
    string provider
    string model
    float temperature
    int max_tokens
    jsonb tools_enabled
    jsonb memory_settings
  }

  tool_executions {
    uuid id PK
    uuid user_id FK
    uuid session_id FK
    string tool_name
    string status
    jsonb input
    jsonb output
  }

  workflows {
    uuid id PK
    uuid user_id FK
    string name
    string status
    jsonb definition
  }

  memories {
    uuid id PK
    uuid user_id FK
    string kind
    text content
    jsonb metadata
  }

  usage_events {
    uuid id PK
    uuid user_id FK
    uuid session_id FK
    string provider
    string model
    int prompt_tokens
    int completion_tokens
    numeric cost_usd
  }
```

