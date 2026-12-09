# MemoryLens AI Architecture

```text
React/MUI -> FastAPI REST API -> SQLAlchemy -> PostgreSQL/pgvector
                                      |
                                      +-> Celery + Redis
                                      +-> Local storage / AWS S3
                                      +-> Hosted inference providers
                                      +-> ReportLab / FFmpeg
```

The implementation separates API schemas, database models, core security/configuration, storage, metadata, hosted inference, reconstruction, and export services. NGINX serves the frontend and reverse-proxies `/api/` requests in Docker deployments.

Identity and album ownership are enforced through JWT user context and owner foreign keys. Hosted processing is explicitly consent-gated.
