# Production Deployment Guide

## Services

- `frontend` Next.js web app
- `backend` FastAPI API
- `db` PostgreSQL
- `chroma` vector store
- `nginx` reverse proxy

## Deployment flow

1. Configure secrets in `.env`.
2. Build images with `docker compose build`.
3. Start services with `docker compose up -d`.
4. Run database migrations before production traffic.
5. Set up backups for PostgreSQL and Chroma volumes.

## Recommended production hardening

- Use managed PostgreSQL where possible.
- Move secrets to a secret manager.
- Add a real object store for uploaded files.
- Put request logging and metrics behind a centralized observability stack.
- Replace the in-memory repositories with SQLAlchemy-backed repositories.

