# API Design

## Auth

- `POST /api/v1/auth/signup`
- `POST /api/v1/auth/login`
- `POST /api/v1/auth/refresh`
- `GET /api/v1/auth/me`

## Chat

- `POST /api/v1/sessions`
- `GET /api/v1/sessions`
- `GET /api/v1/sessions/{session_id}`
- `POST /api/v1/chat/sessions/{session_id}/messages`
- `GET /api/v1/chat/sessions/{session_id}/stream`

## Documents

- `POST /api/v1/documents/upload`
- `GET /api/v1/documents`
- `GET /api/v1/documents/{document_id}`
- `DELETE /api/v1/documents/{document_id}`
- `POST /api/v1/documents/{document_id}/reindex`

## Tools

- `POST /api/v1/tools/query-db`
- `POST /api/v1/tools/search-documents`
- `POST /api/v1/tools/call-api`
- `POST /api/v1/tools/run-workflow`

## Admin

- `GET /api/v1/admin/users`
- `PATCH /api/v1/admin/users/{user_id}`
- `GET /api/v1/admin/documents`
- `GET /api/v1/admin/usage`
- `GET /api/v1/admin/logs`

## Config

- `GET /api/v1/agents/config`
- `PUT /api/v1/agents/config`
- `GET /api/v1/providers`

