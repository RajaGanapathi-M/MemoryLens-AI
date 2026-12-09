# MemoryLens AI

**AI-Powered Memory Reconstruction System**

Turn unorganized photographs into meaningful digital memories, chronological timelines, interactive maps, bilingual stories, photo books, audio narratives and narrated videos.

## Overview

MemoryLens AI is a full-stack multimedia application that combines computer vision, metadata extraction, OCR, event organization and generative AI. Users can upload a collection of photographs, reconstruct the available context, review uncertain information and export their memories in multiple formats.

The project uses hosted pretrained AI models rather than requiring large language or vision model weights on the user's computer.

## Features

| Module | Functionality |
| --- | --- |
| Authentication | JWT-based login, registration and owner-scoped albums |
| Dashboard | Overview of albums, media and processing activity |
| Memory albums | Create albums, upload media and browse image previews |
| Metadata extraction | Available EXIF dates, GPS, camera details and image metadata |
| AI image understanding | English and Tamil descriptions with hosted vision inference |
| OCR | Extract visible text as supporting evidence; raw OCR is hidden in the gallery |
| Event reconstruction | Group memories using available temporal and contextual evidence |
| Timeline | Chronological organization and manual date review |
| Journey Map | Interactive location markers and user-confirmed location corrections |
| Story Studio | Editable English and Tamil narratives with selectable storytelling styles |
| Story drafts | Album-wise, account-scoped restoration within the browser session |
| PDF export | Browser-rendered Unicode photo books and bilingual story books |
| MP3 export | English or Tamil text-to-speech narration with optional instrumental music |
| MP4 export | Standard photo slideshows and narrated HD videos with sentence timing, caption matching and fallback photo rotation |
| Privacy | User consent for external AI processing and location features |
| Administration | Role-aware dashboard and system-level statistics |

Features above describe the development implementation, not a claim of production readiness or independent validation of every integration.

## Technology stack

| Layer | Technologies |
| --- | --- |
| Frontend | React, Vite, Material UI |
| Backend | Python, FastAPI, SQLAlchemy, Pydantic |
| Database | PostgreSQL with pgvector-enabled Docker image |
| AI inference | Hugging Face hosted models / custom inference Space |
| Visual processing | Pillow, EXIF extraction, OCR / Tesseract |
| Story generation | Hosted language model and Tamil translation pipeline |
| Map | Leaflet, OpenStreetMap, external geocoding providers |
| Audio | gTTS, locally synthesized instrumental accompaniment |
| Video | FFmpeg via imageio-ffmpeg, H.264 and AAC encoding |
| Development | Docker Compose, Git, GitHub Actions, PowerShell |

The repository also contains scaffolding for Redis/Celery, optional object storage and deployment. These are not required for the basic local demonstration, and their production integration should be validated separately.

## System architecture

```mermaid
flowchart TD
    U[User] --> UI[React and Material UI]
    UI --> API[FastAPI REST API]
    API --> DB[(PostgreSQL)]
    API --> FS[Private local media storage]
    API --> M[Metadata and OCR pipeline]
    M --> AI[Hosted AI inference]
    M --> E[Event and timeline reconstruction]
    E --> S[Bilingual Story Studio]
    AI --> S
    S --> P[Browser PDF export]
    S --> T[Text-to-speech with consent]
    T --> A[MP3 narration and music]
    T --> V[FFmpeg video rendering]
    FS --> V
    V --> MP[MP4 memory video]
```

### Processing workflow

1. Create an album and upload sample images.
2. Extract available metadata and analyze visual content.
3. Organize memories into events and reconstruct their timeline.
4. Review or confirm dates and locations.
5. Generate a story in English and Tamil.
6. Edit the narrative and export a PDF, MP3 or MP4.

## Repository structure

```text
MemoryLens-AI/
├── .github/                 # CI workflow configuration
├── backend/
│   ├── app/
│   │   ├── core/            # Configuration and authentication
│   │   ├── services/        # AI, reconstruction and export services
│   │   ├── main.py          # FastAPI application
│   │   ├── models.py        # Database models
│   │   └── schemas.py       # API schemas
│   └── requirements.txt
├── docs/                    # Architecture documentation
├── frontend/
│   ├── src/
│   │   ├── pages/           # Application modules
│   │   └── api/             # API client
│   ├── package.json
│   └── package-lock.json
├── scripts/                 # Development scripts
├── docker-compose.yml
├── .env.example              # Sanitized configuration template, if supplied
├── .gitignore
└── README.md
```

Runtime media, generated exports, virtual environments and private configuration are intentionally excluded from Git.

## Getting started (Windows)

### Prerequisites

- Python 3.12
- Node.js and npm (a version compatible with the frontend's Vite configuration)
- Git
- Docker Desktop with Docker Compose
- Internet connectivity for configured hosted AI and text-to-speech services
- Access to the project's hosted AI inference endpoint

### 1. Clone the repository

Clone the repository using its HTTPS or SSH URL from GitHub, then open the project root in VS Code.

```powershell
git clone <your-repository-url> MemoryLens-AI
cd MemoryLens-AI
```

If the project is already on your computer, simply open its existing root folder.

### 2. Configure environment variables

If a sanitized `.env.example` is included, copy it only when `.env` does not already exist:

```powershell
if (!(Test-Path .env) -and (Test-Path .env.example)) {
    Copy-Item .env.example .env
}
```

Configure the required values using the current `backend/app/core/config.py` and hosted inference service configuration.

| Setting | Purpose |
| --- | --- |
| `DATABASE_URL` | PostgreSQL connection URL, matching Docker configuration |
| `JWT_SECRET_KEY` | Strong, randomly generated authentication secret |
| `HF_TOKEN` | Hugging Face access token, if required by the configured endpoint |
| Hosted AI endpoint and model settings | Use the exact names expected by the current backend |
| `REDIS_URL` | Redis connection, if the worker workflow is enabled |

Never commit your real `.env`, access tokens or database credentials. Use placeholders in `.env.example`. Rotate any credentials that have been exposed.

**Note:** The hosted inference Space must be available and compatible with the current backend. Credentials alone do not establish a working inference service.

### 3. Start PostgreSQL

Open Docker Desktop, then run:

```powershell
docker compose up -d postgres
docker compose ps
```

### 4. Install backend dependencies

From the project root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r backend\requirements.txt
python -m pip install gTTS imageio-ffmpeg
```

The last two packages are required by the updated story export service. They should also be added to `backend/requirements.txt` before distributing the project.

Verify the FFmpeg executable bundled or located by `imageio-ffmpeg`:

```powershell
python -c "import imageio_ffmpeg, subprocess; subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), '-version'], check=True)"
```

### 5. Run the backend (Terminal 1)

From the project root:

```powershell
.\.venv\Scripts\Activate.ps1
cd backend
python -m uvicorn app.main:app --reload --port 8000
```

### 6. Run the frontend (Terminal 2)

Open a separate terminal at the project root:

```powershell
cd frontend
npm install
npm run dev
```

## Local application links

| Service | URL |
| --- | --- |
| Web application | http://localhost:5173 |
| Albums | http://localhost:5173/album |
| Timeline | http://localhost:5173/timeline |
| Journey Map | http://localhost:5173/map |
| Story Studio | http://localhost:5173/story |
| Swagger API documentation | http://localhost:8000/docs |
| Backend health check | http://localhost:8000/api/health |

These are local development addresses, not public deployment URLs. Both application processes and PostgreSQL must be running.

## Key API endpoints

The authenticated API is documented in Swagger. The main workflow uses the following routes:

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | `/api/health` | Basic API health |
| POST | `/api/auth/register` | Register a user |
| POST | `/api/auth/login` | Authenticate |
| GET | `/api/auth/me` | Current authenticated user |
| GET | `/api/albums` | List owned albums |
| POST | `/api/albums` | Create an album |
| GET | `/api/albums/{album_id}` | Album details |
| POST | `/api/albums/{album_id}/media` | Upload media |
| POST | `/api/albums/{album_id}/process` | Run reconstruction |
| POST | `/api/albums/{album_id}/story` | Generate a memory story |
| POST | `/api/albums/{album_id}/export/mp4` | Export a standard slideshow |
| POST | `/api/albums/{album_id}/story/export` | Export narrated MP3 or MP4 |

The current story PDF workflow uses browser print rendering to support Tamil text shaping. Use Swagger to verify the precise request schemas in the checked-out version.

## Demonstration guide

Use a small collection of synthetic or consented sample photos with distinct subjects and known dates. Avoid uploading private photographs or sensitive location details to a public demonstration.

- Log in with a demo account and review privacy settings.
- Create an album named **My Memory Journey**.
- Upload photographs and select **Run Reconstruction**.
- Review English/Tamil descriptions, timeline events and map markers.
- Open **Story Studio**, choose the album and a storytelling style.
- Generate the narrative, switch languages and edit the text if necessary.
- Navigate away and return to verify story draft restoration.
- Select **Download Story PDF**, then **Print / Save as PDF**.
- Select the desired language and enable or disable background music.
- Download the MP3 and MP4 story exports and verify their playback.

## Multimedia export

The narrated video pipeline splits the selected story into sentences, generates speech for each segment, measures its duration and builds a photo scene plan. Caption similarity is used to select relevant photographs. Ordered or alternative album photos are used when matching is uncertain or a scene would remain on one photo for too long.

The video renderer combines timed photographs, narration and optional original synthetic instrumental music into a 1280 × 720 H.264 MP4 with AAC audio. The audio-only option produces MP3 narration with optional music.

## Testing and troubleshooting

From the project root, check the backend and frontend separately:

```powershell
.\.venv\Scripts\Activate.ps1
cd backend
python -m compileall -q app
python -m pytest -q
```

In another terminal:

```powershell
cd frontend
npm run build
```

Run the test commands if the corresponding tests are included in the repository. A successful build is not a substitute for end-to-end testing.

| Problem | What to check |
| --- | --- |
| Backend cannot connect to database | Docker Desktop, PostgreSQL status and `DATABASE_URL` |
| Hosted AI unavailable | Endpoint status, access permissions, configuration and user consent |
| FFmpeg not found | Verify the active virtual environment and `imageio-ffmpeg` executable |
| Location search fails | External geocoding availability; try a simpler public locality query |
| Story missing after navigation | Browser session storage, authenticated user and selected album |
| PDF has no full story | Use Story Studio's story PDF export rather than the album-only photo book |
| TTS export fails | Internet connectivity, provider availability and narration consent |

## Privacy and responsible AI

- Albums and media should be accessible only to their authorized owners.
- External AI and online narration require consent; eligible image content or story text may leave the local application for processing.
- Never include private media, GPS records, credentials, generated exports or database backups in public Git commits.
- AI-generated captions, stories and inferred metadata may contain errors. Review them before sharing.
- A date or place visible in a screenshot is not proof of the photograph's actual capture time or location.
- Browser session drafts are temporary and may be lost when the tab is closed.

## Current status and future scope

**Status:** Local development and demonstration prototype.

Basic album slideshow rendering and narrated audio/video exports have been exercised with sample output files. The subsequent story-restoration and scene-rotation changes require final regression testing. The complete system has not been independently audited or certified for production.

Planned improvements:

- Durable, database-backed story drafts and version history.
- Stronger multilingual semantic matching and manually editable video scenes.
- More advanced event clustering and calibrated metadata confidence.
- End-to-end video understanding, keyframe extraction and speech transcription.
- More reliable geocoding and robust handling of provider outages.
- Production deployment, secure object storage and comprehensive integration tests.


## 👤 Author

**Raja Ganapathi M**

📧 rajaganapathimaharajan@gmail.com · 🔗 [LinkedIn](https://www.linkedin.com/in/rajaganapathi-m) · 💻 [GitHub](https://github.com/RajaGanapathi-M)

---
