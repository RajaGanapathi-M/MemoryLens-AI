# MemoryLens AI

MemoryLens AI is a full-stack multimodal memory reconstruction application built with React, MUI, FastAPI, SQLAlchemy, PostgreSQL/pgvector, Redis, Celery, AWS S3, FFmpeg, and hosted inference providers.

## Verified implementation scope

- JWT registration/login and role-aware API authorization
- Private, owner-scoped albums
- JPG, PNG, HEIC, MP4, and MOV upload validation
- Local secure media storage plus optional AWS S3 upload
- EXIF capture dates, GPS, camera, dimensions, thumbnails, SHA-256 deduplication
- Consent-gated hosted AI story and caption/provider interfaces
- DBSCAN event reconstruction and missing metadata estimation
- Media correction and confidence review
- Interactive React timeline and Leaflet/OpenStreetMap journey page
- Editable narrative studio
- Real ReportLab PDF export
- Real FFmpeg MP4 slideshow export
- Docker Compose, NGINX, GitHub Actions, and Windows PowerShell scripts

## Start locally

1. Copy `.env.example` to `.env`.
2. Optionally configure PostgreSQL, Redis, AWS S3, and hosted provider credentials.
3. On Windows PowerShell:

```powershell
.\scripts\setup-windows.ps1
.\scripts\start-backend.ps1
.\scripts\start-frontend.ps1
.\scripts\start-workers.ps1
```

Open `http://localhost:5173`. API documentation is at `http://localhost:8000/docs`.

## Docker

```powershell
docker compose up --build
```

The stack exposes the frontend on port 5173 and the API on port 8000.

## Hosted AI configuration

Hosted calls remain disabled unless the user grants cloud inference consent and the corresponding backend token is configured. Supported provider environment variables are documented in `.env.example`.

The story provider uses a configurable OpenRouter or Anthropic API. BLIP uses a Hugging Face router/dedicated endpoint. Provider endpoints and model availability must be checked against the provider's current official documentation before production use.

## Live integrations pending credentials

- AWS S3 objects require AWS credentials and a bucket.
- Hosted BLIP, CLIP, Whisper, embeddings, and LLM responses require provider credentials and approved endpoint schemas.
- PostgreSQL/Redis/Celery require the infrastructure in Docker Compose or local services.
- AWS EC2 deployment requires an authorized account and resources.

No live provider calls or deployment URL are claimed.

## Testing

```powershell
cd backend
pytest -q
cd ..\frontend
npm test
npm run build
```
# MemoryLens-AI
