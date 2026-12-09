import hashlib
import mimetypes
from datetime import datetime
from pathlib import Path
from uuid import uuid4

from click import prompt
from fastapi import Depends, FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import create_access_token, create_refresh_token, get_current_user, hash_password, require_admin, verify_password
from app.database import Base, engine, get_db
from app.models import Album, Media, ProcessingJob, ProcessingStatus, Role, User
from app.schemas import (
    AlbumCreate,
    AlbumResponse,
    ConsentRequest,
    JobResponse,
    LoginRequest,
    MediaCorrection,
    MediaResponse,
    RegisterRequest,
    TokenResponse,
    UserResponse,
)
from app.services.export import generate_pdf
from app.services.metadata import create_thumbnail, extract_image_metadata, sha256_bytes
from app.services.providers import generate_story
from app.services.reconstruction import cluster_media, estimate_missing
from app.services.storage import store_upload
from app.services.slideshow import generate_slideshow
from app.services.hosted_ai import (
    generate_hosted_story,
    AIProviderError
)

from app.services.intelligent_clustering import (
    cluster_intelligent
)

from app.services.event_evidence import (
    collect_event_evidence
)

from app.services.confidence_scoring import (
    calculate_event_confidence,
    confidence_label
)

from app.services.event_clustering import (
    get_capture_timestamp
)

from app.services.ai_pipeline import process_image
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="MemoryLens AI API",
    version="1.0.0",
    description="Multimodal memory reconstruction API",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in settings.cors_origins.split(",")],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health():
    return {"status": "healthy", "database": "configured", "time": datetime.utcnow().isoformat()}


@app.post("/api/auth/register", response_model=UserResponse)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    if db.query(User).filter(User.email == payload.email.lower()).first():
        raise HTTPException(status_code=409, detail="Email already registered")
    user = User(email=payload.email.lower(), full_name=payload.full_name, hashed_password=hash_password(payload.password))
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@app.post("/api/auth/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.lower()).first()
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    return TokenResponse(access_token=create_access_token(user.id), refresh_token=create_refresh_token(user.id))


@app.get("/api/auth/me", response_model=UserResponse)
def me(user: User = Depends(get_current_user)):
    return user


@app.put("/api/privacy/consents", response_model=UserResponse)
def update_consents(payload: ConsentRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    user.cloud_ai_consent = payload.cloud_ai
    user.gps_consent = payload.gps
    user.face_consent = payload.face_grouping
    db.commit()
    db.refresh(user)
    return user


@app.post("/api/albums", response_model=AlbumResponse)
def create_album(payload: AlbumCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    album = Album(owner_id=user.id, title=payload.title, description=payload.description, style=payload.style, language=payload.language)
    db.add(album)
    db.commit()
    db.refresh(album)
    return album


@app.get("/api/albums", response_model=list[AlbumResponse])
def list_albums(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return db.query(Album).filter(Album.owner_id == user.id).order_by(Album.created_at.desc()).all()


@app.get("/api/albums/{album_id}")
def get_album(album_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    album = db.query(Album).filter(Album.id == album_id, Album.owner_id == user.id).first()
    if not album:
        raise HTTPException(status_code=404, detail="Album not found")
    media = db.query(Media).filter(Media.album_id == album.id).all()
    events = db.query(__import__("app.models", fromlist=["Event"]).Event).filter(__import__("app.models", fromlist=["Event"]).Event.album_id == album.id).all()
    return {"album": album, "media": media, "events": events}


ALLOWED_TYPES = {
    "image/jpeg": "image",
    "image/png": "image",
    "image/heic": "image",
    "image/webp": "image",
    "image/gif": "image",
    "video/mp4": "video",
    "video/quicktime": "video",
    "video/webm": "video",
}

@app.post("/api/albums/{album_id}/media")
async def upload_media(album_id: str, files: list[UploadFile] = File(...), db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    album = db.query(Album).filter(Album.id == album_id, Album.owner_id == user.id).first()
    if not album:
        raise HTTPException(status_code=404, detail="Album not found")
    uploaded = []
    for upload in files:
        mime = upload.content_type or mimetypes.guess_type(upload.filename or "")[0] or ""
        if mime not in ALLOWED_TYPES:
            raise HTTPException(status_code=415, detail=f"Unsupported file type: {mime or 'unknown'}")
        s3_key, local_path = await store_upload(user.id, album_id, upload)
        data = Path(local_path).read_bytes() if local_path else b""
        sha = sha256_bytes(data)
        duplicate = db.query(Media).filter(Media.owner_id == user.id, Media.sha256 == sha).first()
        media_type = ALLOWED_TYPES[mime]
        metadata = {}
        if local_path and media_type == "image":
            try:
                metadata = extract_image_metadata(local_path)
            except Exception:
                metadata = {}
            thumbnail_dir = str(Path(local_path).parent / "thumbnails")
            thumbnail_key = create_thumbnail(local_path, thumbnail_dir)
        else:
            thumbnail_key = None
        media = Media(
            album_id=album_id,
            owner_id=user.id,
            filename=Path(upload.filename or "upload").name,
            media_type=media_type,
            mime_type=mime,
            size_bytes=len(data),
            sha256=sha,
            s3_key=s3_key,
            local_path=local_path,
            thumbnail_key=thumbnail_key,
            original_timestamp=metadata.get("captured_at"),
            latitude=metadata.get("latitude"),
            longitude=metadata.get("longitude"),
            location_source="verified_exif" if metadata.get("latitude") is not None else "unknown",
            timestamp_source="verified_exif" if metadata.get("captured_at") else "unknown",
            confidence=100 if metadata.get("captured_at") else 0,
            width=metadata.get("width"),
            height=metadata.get("height"),
            camera_make=metadata.get("camera_make", ""),
            camera_model=metadata.get("camera_model", ""),
        )
        db.add(media)
        db.flush()
        uploaded.append({"id": media.id, "filename": media.filename, "duplicate": duplicate is not None})
    db.commit()
    return {"uploaded": uploaded}


@app.post("/api/albums/{album_id}/process", response_model=JobResponse)
def process_album(album_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    album = db.query(Album).filter(Album.id == album_id, Album.owner_id == user.id).first()
    if not album:
        raise HTTPException(status_code=404, detail="Album not found")
    if not user.cloud_ai_consent:
        raise HTTPException(
        status_code=403,
        detail="Explicit hosted AI consent is required"
    )
    media = db.query(Media).filter(
        Media.album_id == album_id,
        Media.owner_id == user.id
    ).all()
    if not media:
        raise HTTPException(status_code=400, detail="Upload media first")

    analyzed = 0
    cache_hits = 0
    fallback_count = 0

    try:
        for item in media:

            # Skip videos and user-confirmed images
            if (
                item.media_type != "image"
                or item.review_status == "user_confirmed"
            ):
                continue

            if not item.local_path:
                raise FileNotFoundError(
                    "Local image file missing"
                )

            # Unified AI pipeline
            result = process_image(
                image_path=item.local_path,
                user_id=user.id,
                allow_hosted_ai=user.cloud_ai_consent
            )

            if not isinstance(result, dict):
                raise ValueError(
                    "Invalid vision response"
                )


            # Preserve usable partial AI results

            pending = bool(
                result.get("status") == "partial"
                or result.get("ai_analysis_pending")
            )

            if pending:
                fallback_count += 1

            if not item.width:
                item.width = result.get("width")

            if not item.height:
                item.height = result.get("height")

            if result.get("cache_hit"):
                cache_hits += 1

            english = str(
                result.get("caption_english") or ""
            ).strip()

            tamil = str(
                result.get("caption_tamil") or ""
            ).strip()

            raw_ocr = str(
                result.get("ocr_text") or ""
            ).strip()

            # Save complete bilingual captions.

            if english and tamil:

                item.caption = (
                    f"English: {english}\n\n"
                    f"தமிழ்: {tamil}"
                )

            # Preserve English even if Tamil fails.
            # Do not replace an existing caption
            # with an incomplete result.

            elif english and not item.caption:

                item.caption = f"English: {english}"

            elif tamil and not item.caption:

                item.caption = f"தமிழ்: {tamil}"

            # Save OCR independently of translation.

            ocr = []

            if raw_ocr:
                ocr.append(raw_ocr)

            for field in (
                "visible_date",
                "visible_time",
                "visible_location"
            ):

                value = result.get(field)

                if isinstance(value, str) and value.strip():

                    ocr.append(
                        f"{field}: {value.strip()} "
                        "(unverified image text)"
                    )

            if ocr:

                item.ocr_text = "\n".join(
                    dict.fromkeys(ocr)
                )

            # Log individual processing stages.
            # Never log image contents or API secrets.

            print(
                "[VISION]",
                "status=", result.get("status"),
                "provider=", result.get("provider"),
                "english=", bool(english),
                "tamil=", bool(tamil),
                "ocr=", bool(raw_ocr),
                "caption_status=", result.get("caption_status"),
                "translation_status=", result.get("translation_status"),
                "fallback=", result.get("fallback_reason"),
                flush=True
            )

            if english:
                analyzed += 1

            elif not pending:
                fallback_count += 1


        db.flush()

    except AIProviderError as exc:

        db.rollback()

        raise HTTPException(
            status_code=502,
            detail=str(exc)
        ) from exc

    except Exception as exc:

        db.rollback()

        raise HTTPException(
            status_code=502,
            detail=(
                f"Vision analysis failed: "
                f"{type(exc).__name__}"
            )
        ) from exc


    
    # INTELLIGENT TIMELINE RECONSTRUCTION

    Event = __import__(
        "app.models",
        fromlist=["Event"]
    ).Event

    # Preserve events linked to confirmed media

    protected_event_ids = {
        item.event_id
        for item in media
        if item.review_status == "user_confirmed"
        and item.event_id is not None
    }

    rebuild_media = [
        item for item in media
        if item.event_id not in protected_event_ids
    ]

    # Collect local GPS and visual evidence

    evidence_by_id = collect_event_evidence(
        rebuild_media
    )

    # Time + GPS + visual similarity

    clusters = cluster_intelligent(
        rebuild_media,
        evidence_by_id
    )

    # Remove old associations before rebuilding

    for item in rebuild_media:
        item.event_id = None

    db.flush()

    old_events = db.query(Event).filter(
        Event.album_id == album_id
    )

    if protected_event_ids:

        old_events = old_events.filter(
            ~Event.id.in_(protected_event_ids)
        )

    old_events.delete(
        synchronize_session=False
    )

    # Generate reconstructed events

    for index, cluster in enumerate(
        clusters, start=1
    ):

        dates = [
            get_capture_timestamp(item)
            for item in cluster
        ]

        dates = [
            date for date in dates
            if date is not None
        ]

        confidence = calculate_event_confidence(
            cluster,
            evidence_by_id
        )

        label = confidence_label(confidence)

        if dates:

            title = (
                f"Memory Event {index} - "
                f"{min(dates).strftime('%d %b %Y')}"
            )

        else:

            title = f"Undated Memory {index}"

        event = Event(
            album_id=album_id,
            title=title,
            summary=(
                f"Reconstructed from {len(cluster)} "
                f"media item(s). "
                f"Metadata confidence: {label} "
                f"({confidence:.0%})."
            ),
            start_time=min(dates) if dates else None,
            end_time=max(dates) if dates else None,
            confidence=confidence
        )

        db.add(event)
        db.flush()

        for item in cluster:
            item.event_id = event.id

    
    job = ProcessingJob(
        album_id=album_id,
        owner_id=user.id,
        stage="timeline_reconstruction",
        status=ProcessingStatus.completed,
        progress=100,
        message=(
            f"English captions returned: {analyzed} image(s). "
            f"Cache hits: {cache_hits}. "
            f"AI analysis pending: {fallback_count}. "
            "Timeline reconstruction completed."
        )
    )

    db.add(job)
    db.commit()
    db.refresh(job)
    return job


@app.get("/api/media/{media_id}/preview")
def media_preview(
    media_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    media = db.query(Media).filter(
        Media.id == media_id,
        Media.owner_id == user.id
    ).first()

    if not media or media.media_type != "image":
        raise HTTPException(
            status_code=404,
            detail="Image not found"
        )

    root = Path("media").resolve()

    if media.thumbnail_key:
        thumbnail = Path(media.thumbnail_key).resolve()

        if thumbnail.is_relative_to(root) and thumbnail.is_file():
            return FileResponse(
                thumbnail,
                media_type="image/jpeg",
                headers={"Cache-Control": "private, no-store"}
            )

    if not media.local_path:
        raise HTTPException(
            status_code=404,
            detail="Image file missing"
        )

    original = Path(media.local_path).resolve()

    if not original.is_relative_to(root) or not original.is_file():
        raise HTTPException(
            status_code=404,
            detail="Image file missing"
        )

    thumbnail = create_thumbnail(
        str(original),
        str(original.parent / "thumbnails")
    )

    if not thumbnail:
        raise HTTPException(
            status_code=404,
            detail="Preview unavailable"
        )

    media.thumbnail_key = thumbnail
    db.commit()

    return FileResponse(
        thumbnail,
        media_type="image/jpeg",
        headers={"Cache-Control": "private, no-store"}
    )


@app.get("/api/albums/{album_id}/jobs", response_model=list[JobResponse])
def album_jobs(album_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if not db.query(Album).filter(Album.id == album_id, Album.owner_id == user.id).first():
        raise HTTPException(status_code=404, detail="Album not found")
    return db.query(ProcessingJob).filter(ProcessingJob.album_id == album_id).order_by(ProcessingJob.created_at.desc()).all()




@app.patch("/api/albums/{album_id}/media/{media_id}/capture-date")
def confirm_capture_date(
    album_id: str,
    media_id: str,
    payload: dict,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    from datetime import date, datetime, time

    album = db.query(Album).filter(
        Album.id == album_id,
        Album.owner_id == user.id
    ).first()

    if not album:
        raise HTTPException(404, "Album not found")

    item = db.query(Media).filter(
        Media.id == media_id,
        Media.album_id == album_id,
        Media.owner_id == user.id
    ).first()

    if not item:
        raise HTTPException(404, "Media not found")

    try:
        value = payload.get("capture_date")
        selected_date = date.fromisoformat(value)

        if value != selected_date.isoformat():
            raise ValueError()

        if selected_date > date.today():
            raise ValueError()

    except (TypeError, ValueError):
        raise HTTPException(
            400,
            "Enter a valid capture date"
        )

    # Midnight is a storage convention for a date-only value.
    # It is not an inferred or verified capture time.
    item.original_timestamp = datetime.combine(
        selected_date,
        time.min
    )

    item.timestamp_source = "user_confirmed"
    item.date_review = None

    db.commit()
    db.refresh(item)

    return {
        "id": item.id,
        "original_timestamp": item.original_timestamp.isoformat(),
        "timestamp_source": item.timestamp_source,
        "date_precision": "day"
    }



# =====================================================
# JOURNEY MAP AND LOCATION CORRECTION
# =====================================================

def serialize_map_memory(item):

    import re
    import math

    text = str(item.ocr_text or "")

    match = re.search(
        r"^visible_location:\s*(.+?)\s*"
        r"\(unverified image text\)",
        text,
        re.MULTILINE | re.IGNORECASE
    )

    candidate = match.group(1).strip() if match else None

    trusted = item.location_source in (
        "verified_exif",
        "user_confirmed"
    )

    latitude = None
    longitude = None

    if trusted:

        try:
            lat = float(item.latitude)
            lon = float(item.longitude)

            if (
                math.isfinite(lat)
                and math.isfinite(lon)
                and -90 <= lat <= 90
                and -180 <= lon <= 180
            ):
                latitude = lat
                longitude = lon

        except (TypeError, ValueError):
            pass

    recorded = None

    if (
        item.timestamp_source in (
            "verified_exif",
            "user_confirmed"
        )
        and item.original_timestamp
    ):
        recorded = str(item.original_timestamp)[:10]

    date_match = re.search(
        r"^visible_date:\s*(.+?)\s*"
        r"\(unverified image text\)",
        text,
        re.MULTILINE | re.IGNORECASE
    )

    displayed_date = (
        date_match.group(1).strip()
        if date_match else None
    )

    # Be conservative when displayed dates exist.
    # Unresolved date evidence is excluded from connections.

    return {
        "id": str(item.id),
        "filename": item.filename,
        "latitude": latitude,
        "longitude": longitude,
        "location_source": (
            item.location_source
            if latitude is not None else "unknown"
        ),
        "candidate_location": candidate,
        "capture_date": recorded,
        "date_review_resolved": date_review_resolved(item),
        "displayed_date": displayed_date
    }


@app.get("/api/albums/{album_id}/journey-map")
def journey_map_data(
    album_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):

    if not user.gps_consent:
        raise HTTPException(
            403,
            "Enable location consent in Privacy settings"
        )

    album = db.query(Album).filter(
        Album.id == album_id,
        Album.owner_id == user.id
    ).first()

    if not album:
        raise HTTPException(404, "Album not found")

    media = db.query(Media).filter(
        Media.album_id == album_id,
        Media.owner_id == user.id
    ).all()

    return {
        "media": [
            serialize_map_memory(item)
            for item in media
        ]
    }


@app.patch("/api/albums/{album_id}/journey-map/{media_id}")
def confirm_memory_location(
    album_id: str,
    media_id: str,
    payload: dict,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):

    import math

    if not user.gps_consent:
        raise HTTPException(
            403,
            "Location consent is required"
        )

    album = db.query(Album).filter(
        Album.id == album_id,
        Album.owner_id == user.id
    ).first()

    if not album:
        raise HTTPException(404, "Album not found")

    item = db.query(Media).filter(
        Media.id == media_id,
        Media.album_id == album_id,
        Media.owner_id == user.id
    ).first()

    if not item:
        raise HTTPException(404, "Media not found")

    if payload.get("confirmed") is not True:
        raise HTTPException(
            400,
            "Explicit location confirmation required"
        )

    try:

        lat = float(payload["latitude"])
        lon = float(payload["longitude"])

        if not (
            math.isfinite(lat)
            and math.isfinite(lon)
            and -90 <= lat <= 90
            and -180 <= lon <= 180
        ):
            raise ValueError()

    except (TypeError, ValueError, KeyError):

        raise HTTPException(
            400,
            "Invalid GPS coordinates"
        )

    item.latitude = lat
    item.longitude = lon
    item.location_source = "user_confirmed"

    db.commit()
    db.refresh(item)

    return serialize_map_memory(item)



@app.post("/api/albums/{album_id}/place-search")
def search_memory_place(
    album_id: str,
    payload: dict,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):

    import json
    import math

    from urllib.parse import urlencode
    from urllib.request import Request, urlopen

    if not user.gps_consent:
        raise HTTPException(
            403,
            "Location consent is required"
        )

    album = db.query(Album).filter(
        Album.id == album_id,
        Album.owner_id == user.id
    ).first()

    if not album:
        raise HTTPException(404, "Album not found")

    query = payload.get("query")

    if not isinstance(query, str):
        raise HTTPException(400, "Invalid place name")

    import re

    query = query.strip()

    query = re.sub(
        r"\btamil\s*nadu\b",
        "Tamil Nadu",
        query,
        flags=re.IGNORECASE
    )

    query = re.sub(
        r"\s*,\s*",
        ", ",
        query
    )

    query = " ".join(query.split())

    if not 2 <= len(query) <= 100:
        raise HTTPException(
            400,
            "Enter a valid city or town name"
        )



    import logging

    logger = logging.getLogger("memorylens.geocoding")

    def fetch_json(url, params):

        request = Request(
            url + "?" + urlencode(params),
            headers={
                "User-Agent": "MemoryLens-AI/1.0",
                "Accept": "application/json"
            }
        )

        with urlopen(request, timeout=8) as response:
            return json.load(response)

    def make_result(name, lat, lon, provider):

        try:
            lat = float(lat)
            lon = float(lon)
        except (TypeError, ValueError):
            return None

        if not (
            name
            and math.isfinite(lat)
            and math.isfinite(lon)
            and -90 <= lat <= 90
            and -180 <= lon <= 180
        ):
            return None

        return {
            "name": name,
            "latitude": lat,
            "longitude": lon,
            "provider": provider
        }

    def label(values):
        return ", ".join(dict.fromkeys(
            str(value) for value in values if value
        ))

    results = []
    failures = []

    # PRIMARY: Photon / OpenStreetMap

    try:

        data = fetch_json(
            "https://photon.komoot.io/api/",
            {"q": query, "limit": 8}
        )

        for feature in data.get("features", []):

            p = feature.get("properties", {})
            geometry = feature.get("geometry", {})
            coords = geometry.get("coordinates", [])

            if len(coords) != 2:
                continue

            if p.get("housenumber"):
                continue

            if p.get("osm_key") == "building" and (
                p.get("osm_value") in
                ("house", "apartments", "residential")
            ):
                continue

            name = label([
                p.get("name"),
                p.get("locality"),
                p.get("district"),
                p.get("city"),
                p.get("state"),
                p.get("country")
            ])

            result = make_result(
                name, coords[1], coords[0], "photon"
            )

            if result:
                results.append(result)

    except Exception as exc:

        failures.append("Photon")

        logger.warning(
            "Photon failed: %s, HTTP status: %s",
            type(exc).__name__,
            getattr(exc, "code", None)
        )

    if results:
        return {
            "results": results,
            "provider": "photon"
        }

    # FALLBACK: Open-Meteo / GeoNames

    try:

        data = fetch_json(
            "https://geocoding-api.open-meteo.com/v1/search",
            {
                "name": query,
                "count": 8,
                "language": "en",
                "format": "json"
            }
        )

        for place in data.get("results", []):

            name = label([
                place.get("name"),
                place.get("admin1"),
                place.get("country")
            ])

            result = make_result(
                name,
                place.get("latitude"),
                place.get("longitude"),
                "open_meteo"
            )

            if result:
                results.append(result)

        if results:
            return {
                "results": results,
                "provider": "open_meteo"
            }

    except Exception as exc:

        failures.append("Open-Meteo")

        logger.warning(
            "Open-Meteo failed: %s, HTTP status: %s",
            type(exc).__name__,
            getattr(exc, "code", None)
        )

    if failures:
        raise HTTPException(
            502,
            "Location search incomplete. "
            "A geocoding provider is unavailable. "
            "Please retry later."
        )

    return {"results": []}




def review_displayed_date(item):

    import re

    match = re.search(
        r"^visible_date:\s*(.+?)\s*"
        r"\(unverified image text\)",
        str(item.ocr_text or ""),
        re.MULTILINE | re.IGNORECASE
    )

    return match.group(1).strip() if match else None


def review_recorded_date(item):

    if (
        item.original_timestamp
        and item.timestamp_source in (
            "verified_exif",
            "user_confirmed"
        )
    ):
        return str(item.original_timestamp)[:10]

    return None


def parse_review_date(value):

    import re
    from datetime import datetime

    if not isinstance(value, str):
        return None

    value = value.strip()

    numeric = re.fullmatch(
        r"(\d{1,2})[/-](\d{1,2})[/-](\d{4})",
        value
    )

    if numeric:

        first, second, year = map(
            int, numeric.groups()
        )

        if first <= 12 and second <= 12:
            return None

        day = first if first > 12 else second
        month = second if first > 12 else first

        try:
            return datetime(year, month, day).date()
        except ValueError:
            return None

    for fmt in (
        "%Y-%m-%d",
        "%d %B %Y",
        "%d %b %Y"
    ):
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            pass

    return None


def date_review_resolved(item):

    review = item.date_review or {}

    return bool(
        review.get("decision") in (
            "accept",
            "keep",
            "custom",
            "unknown"
        )
        and review.get("recorded") ==
            review_recorded_date(item)
        and review.get("displayed") ==
            review_displayed_date(item)
        and review.get("source") ==
            item.timestamp_source
    )


@app.patch("/api/albums/{album_id}/media/{media_id}/date-review")
def resolve_date_conflict(
    album_id: str,
    media_id: str,
    payload: dict,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):

    from datetime import date, datetime, time

    album = db.query(Album).filter(
        Album.id == album_id,
        Album.owner_id == user.id
    ).first()

    if not album:
        raise HTTPException(404, "Album not found")

    item = db.query(Media).filter(
        Media.id == media_id,
        Media.album_id == album_id,
        Media.owner_id == user.id
    ).with_for_update().first()

    if not item:
        raise HTTPException(404, "Media not found")

    if payload.get("confirmed") is not True:
        raise HTTPException(
            400, "Explicit confirmation required"
        )

    action = payload.get("action")
    recorded = review_recorded_date(item)
    displayed = review_displayed_date(item)

    if (
        payload.get("expected_recorded") != recorded
        or payload.get("expected_displayed") != displayed
    ):
        raise HTTPException(
            409,
            "Date evidence changed. Refresh and review again."
        )

    if action == "keep":

        if not recorded:
            raise HTTPException(
                400, "No recorded date available"
            )

    elif action in ("accept", "custom"):

        value = (
            displayed if action == "accept"
            else payload.get("capture_date")
        )

        selected = parse_review_date(value)

        if not selected or selected > date.today():
            raise HTTPException(
                400, "Invalid or ambiguous capture date"
            )

        item.original_timestamp = datetime.combine(
            selected, time.min
        )

        item.timestamp_source = "user_confirmed"

    elif action == "unknown":

        item.original_timestamp = None
        item.timestamp_source = "unknown"

    else:

        raise HTTPException(
            400, "Invalid review action"
        )

    if action != "keep" and hasattr(
        item, "estimated_timestamp"
    ):
        item.estimated_timestamp = None

    item.date_review = {
        "decision": action,
        "recorded": review_recorded_date(item),
        "displayed": review_displayed_date(item),
        "source": item.timestamp_source,
        "previous_recorded": recorded
    }

    db.commit()
    db.refresh(item)

    return {
        "id": str(item.id),
        "original_timestamp": (
            item.original_timestamp.isoformat()
            if item.original_timestamp else None
        ),
        "timestamp_source": item.timestamp_source,
        "date_review": item.date_review
    }



@app.post("/api/albums/{album_id}/refresh-events")
def refresh_event_reconstruction(
    album_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):

    from datetime import date, datetime, time
    from app.models import Event

    album = db.query(Album).filter(
        Album.id == album_id,
        Album.owner_id == user.id
    ).with_for_update().first()

    if not album:
        raise HTTPException(404, "Album not found")

    media = db.query(Media).filter(
        Media.album_id == album_id,
        Media.owner_id == user.id
    ).with_for_update().all()

    events = db.query(Event).filter(
        Event.album_id == album_id
    ).all()

    def usable_date(item):

        recorded = review_recorded_date(item)

        if not recorded:
            return None

        try:
            value = date.fromisoformat(recorded)
        except ValueError:
            return None

        if value > date.today():
            return None

        displayed = review_displayed_date(item)

        if displayed:

            candidate = parse_review_date(displayed)

            if (
                candidate != value
                and not date_review_resolved(item)
            ):
                return None

        return value

    results = []
    updated = 0

    try:

        for event in events:

            members = [
                item for item in media
                if item.event_id == event.id
            ]

            if not members:
                continue

            dates = [
                usable_date(item)
                for item in members
            ]

            known = [
                value for value in dates
                if value is not None
            ]

            start = min(known) if known else None
            end = max(known) if known else None

            coverage = round(
                len(known) / len(members) * 100, 2
            )

            event.start_time = (
                datetime.combine(start, time.min)
                if start else None
            )

            event.end_time = (
                datetime.combine(end, time.min)
                if end else None
            )

            results.append({
                "id": str(event.id),
                "title": event.title,
                "media_count": len(members),
                "usable_dates": len(known),
                "uncertain_dates": len(members) - len(known),
                "start_date": start.isoformat() if start else None,
                "end_date": end.isoformat() if end else None,
                "date_evidence_score": coverage
            })

            updated += 1

        db.commit()

    except Exception:
        db.rollback()
        raise

    return {
        "updated_events": updated,
        "total_media": len(media),
        "unassigned_media": sum(
            item.event_id is None for item in media
        ),
        "events": results
    }



@app.post("/api/albums/{album_id}/suggest-dates")
def suggest_missing_dates(
    album_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):

    from datetime import date
    from PIL import Image, ImageOps, ImageChops, ImageStat

    album = db.query(Album).filter(
        Album.id == album_id,
        Album.owner_id == user.id
    ).first()

    if not album:
        raise HTTPException(404, "Album not found")

    media = db.query(Media).filter(
        Media.album_id == album_id,
        Media.owner_id == user.id
    ).all()

    if len(media) > 200:
        raise HTTPException(
            400,
            "Prototype inference supports up to 200 media items."
        )

    root = Path("media").resolve()

    def fingerprint(item):

        if item.media_type != "image":
            return None

        if not item.local_path:
            return None

        try:

            path = Path(item.local_path).resolve()

            if not path.is_relative_to(root):
                return None

            if not path.is_file():
                return None

            with Image.open(path) as source:

                image = ImageOps.exif_transpose(
                    source
                ).convert("RGB")

                ratio = image.width / image.height

                small = image.resize(
                    (32, 32),
                    Image.Resampling.LANCZOS
                )

                gray = image.convert("L").resize(
                    (9, 8),
                    Image.Resampling.LANCZOS
                )

                pixels = list(gray.getdata())

                bits = tuple(
                    pixels[y * 9 + x] >
                    pixels[y * 9 + x + 1]
                    for y in range(8)
                    for x in range(8)
                )

                return bits, small, ratio

        except Exception:
            return None

    def similarity(first, second):

        if first is None or second is None:
            return None

        bits_a, image_a, ratio_a = first
        bits_b, image_b, ratio_b = second

        distance = sum(
            a != b
            for a, b in zip(bits_a, bits_b)
        )

        difference = ImageChops.difference(
            image_a, image_b
        )

        mean_error = sum(
            ImageStat.Stat(difference).mean
        ) / 3

        aspect_error = abs(
            ratio_a - ratio_b
        ) / max(ratio_a, ratio_b)

        if (
            distance <= 4
            and mean_error <= 10
            and aspect_error <= 0.03
        ):
            return round(
                (1 - distance / 64) * 100,
                2
            )

        return None

    references = []

    for item in media:

        recorded = review_recorded_date(item)

        if not recorded:
            continue

        known_date = parse_review_date(recorded)

        if not known_date or known_date > date.today():
            continue

        raw = review_displayed_date(item)

        if (
            raw
            and parse_review_date(raw) != known_date
            and not date_review_resolved(item)
        ):
            continue

        signature = fingerprint(item)

        if signature is not None:
            references.append((
                item,
                known_date,
                signature
            ))

    suggestions = []
    pending = 0

    for item in media:

        if item.media_type != "image":
            continue

        if review_recorded_date(item):
            continue

        if (
            (item.date_review or {}).get("decision")
            == "unknown"
            and date_review_resolved(item)
        ):
            continue

        pending += 1

        raw_date = review_displayed_date(item)
        ocr_date = parse_review_date(raw_date)

        candidates = []

        if ocr_date and ocr_date <= date.today():

            candidates.append({
                "date": ocr_date.isoformat(),
                "source": "OCR displayed date",
                "similarity": None
            })

        signature = fingerprint(item)

        matched_dates = {}

        for reference, known_date, ref_signature in references:

            score = similarity(
                signature,
                ref_signature
            )

            if score is None:
                continue

            key = known_date.isoformat()
            previous = matched_dates.get(key)

            if (
                previous is None
                or score > previous["similarity"]
            ):
                matched_dates[key] = {
                    "date": key,
                    "source": "Near-duplicate image",
                    "reference": reference.filename,
                    "similarity": score
                }

        candidates.extend(matched_dates.values())

        unique_dates = {
            value["date"]
            for value in candidates
        }

        suggestions.append({
            "id": str(item.id),
            "filename": item.filename,
            "candidates": candidates,
            "conflict": len(unique_dates) > 1,
            "suggested_date": (
                next(iter(unique_dates))
                if len(unique_dates) == 1
                else None
            )
        })

    return {
        "pending": pending,
        "suggestions": suggestions
    }



@app.post("/api/albums/{album_id}/cluster-preview")
def preview_event_clusters(
    album_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):

    import math
    import numpy as np

    from datetime import date
    from sklearn.cluster import DBSCAN
    from PIL import Image, ImageOps

    album = db.query(Album).filter(
        Album.id == album_id,
        Album.owner_id == user.id
    ).first()

    if not album:
        raise HTTPException(404, "Album not found")

    media = db.query(Media).filter(
        Media.album_id == album_id,
        Media.owner_id == user.id
    ).all()

    if len(media) > 200:
        raise HTTPException(
            400, "Maximum 200 items for cluster preview"
        )

    if not media:
        return {
            "total_media": 0,
            "total_events": 0,
            "events": []
        }

    root = Path("media").resolve()

    def capture(item):

        recorded = review_recorded_date(item)
        value = parse_review_date(recorded)

        if not value or value > date.today():
            return None

        raw = review_displayed_date(item)

        if (
            raw
            and parse_review_date(raw) != value
            and not date_review_resolved(item)
        ):
            return None

        return value

    def gps(item):

        if not user.gps_consent:
            return None

        if item.location_source not in (
            "verified_exif", "user_confirmed"
        ):
            return None

        try:
            lat = float(item.latitude)
            lon = float(item.longitude)

            if (
                math.isfinite(lat)
                and math.isfinite(lon)
                and abs(lat) <= 90
                and abs(lon) <= 180
            ):
                return lat, lon

        except (TypeError, ValueError):
            pass

        return None

    def distance_km(a, b):

        lat1, lon1 = map(math.radians, a)
        lat2, lon2 = map(math.radians, b)

        h = (
            math.sin((lat2-lat1)/2)**2
            + math.cos(lat1)
            * math.cos(lat2)
            * math.sin((lon2-lon1)/2)**2
        )

        h = max(0, min(1, h))

        return 6371 * 2 * math.asin(math.sqrt(h))

    def image_hash(item):

        if item.media_type != "image":
            return None

        try:
            path = Path(item.local_path).resolve()

            if not path.is_relative_to(root):
                return None

            with Image.open(path) as source:

                image = ImageOps.exif_transpose(
                    source
                ).convert("L").resize((9, 8))

                pixels = list(image.getdata())

                return [
                    pixels[y*9+x] > pixels[y*9+x+1]
                    for y in range(8)
                    for x in range(8)
                ]

        except Exception:
            return None

    dates = [capture(item) for item in media]
    locations = [gps(item) for item in media]
    hashes = [image_hash(item) for item in media]

    n = len(media)

    matrix = np.ones((n, n), dtype=float)
    np.fill_diagonal(matrix, 0)

    for i in range(n):

        for j in range(i+1, n):

            # Uncertain dates are not automatically grouped.
            if not dates[i] or not dates[j]:
                continue

            days = abs((dates[i]-dates[j]).days)

            if days > 1:
                continue

            geo_match = False
            visual_match = False

            if locations[i] and locations[j]:

                km = distance_km(
                    locations[i], locations[j]
                )

                if km > 10:
                    continue

                geo_match = True

            if hashes[i] is not None and hashes[j] is not None:

                differences = sum(
                    a != b
                    for a, b in zip(hashes[i], hashes[j])
                )

                visual_match = differences <= 4

            if geo_match or visual_match:
                matrix[i, j] = 0
                matrix[j, i] = 0

    labels = DBSCAN(
        eps=0.5,
        min_samples=2,
        metric="precomputed"
    ).fit_predict(matrix)

    groups = {}

    for index, label in enumerate(labels):

        key = (
            f"single-{index}"
            if label == -1
            else f"cluster-{label}"
        )

        groups.setdefault(key, []).append(index)

    results = []

    for members in groups.values():

        known = [
            dates[i] for i in members
            if dates[i] is not None
        ]

        pairs = [
            matrix[i,j] == 0
            for pos,i in enumerate(members)
            for j in members[pos+1:]
        ]

        consistency = (
            round(sum(pairs)/len(pairs)*100, 2)
            if pairs else None
        )

        results.append({
            "start_date": min(known).isoformat() if known else None,
            "end_date": max(known).isoformat() if known else None,
            "media_count": len(members),
            "members": [media[i].filename for i in members],
            "consistency": consistency,
            "requires_review": (
                len(known) != len(members)
                or (consistency is not None and consistency < 100)
            )
        })

    results.sort(
        key=lambda item: item["start_date"] or "9999"
    )

    return {
        "algorithm": "DBSCAN",
        "total_media": n,
        "total_events": len(results),
        "events": results
    }


@app.post("/api/albums/{album_id}/story")
async def generate_album_story(
    album_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    style_override: str | None = None
):
    import asyncio
    import json
    import re

    from app.services.hosted_ai import call_space

    album = db.query(Album).filter(
        Album.id == album_id,
        Album.owner_id == user.id
    ).first()

    if not album:
        raise HTTPException(404, "Album not found")

    if not user.cloud_ai_consent:
        raise HTTPException(
            403,
            "Hosted AI consent is required"
        )

    media = db.query(Media).filter(
        Media.album_id == album_id,
        Media.owner_id == user.id
    ).all()

    styles = {
        "diary": "Diary",
        "travel journal": "Travel Journal",
        "family album": "Family Album",
        "festival recap": "Festival Recap"
    }

    style_key = str(
        album.style or "Diary"
    ).lower().replace("_", " ").replace("-", " ")

    style = styles.get(style_key.strip(), "Diary")

    if style_override is not None:

        if style_override not in styles.values():
            raise HTTPException(400, "Invalid story style")

        style = style_override



    # Stable ordering based on trusted capture dates.
    # Undated media are placed separately at the end.

    def normalize_date(value):

        from datetime import datetime

        if not value:
            return None

        value = str(value).strip()

        numeric = re.fullmatch(
            r"(\d{1,2})[/-](\d{1,2})[/-](\d{4})",
            value
        )

        if numeric:

            first, second, year = map(
                int, numeric.groups()
            )

            if first <= 12 and second <= 12:
                return None

            if first > 12:
                day, month = first, second
            else:
                month, day = first, second

            try:
                return datetime(
                    year, month, day
                ).date().isoformat()

            except ValueError:
                return None

        for fmt in (
            "%Y-%m-%d",
            "%d %B %Y",
            "%d %b %Y"
        ):

            try:
                return datetime.strptime(
                    value, fmt
                ).date().isoformat()

            except ValueError:
                pass

        return None


    def date_details(item):

        recorded = None

        trusted = item.timestamp_source in (
            "verified_exif",
            "user_confirmed"
        )

        if trusted and item.original_timestamp:

            recorded = normalize_date(
                str(item.original_timestamp)[:10]
            )

        match = re.search(
            r"^visible_date:\s*(.+?)\s*"
            r"\(unverified image text\)",
            str(item.ocr_text or ""),
            flags=re.MULTILINE | re.IGNORECASE
        )

        raw = match.group(1).strip() if match else None

        candidate = normalize_date(raw)

        needs_review = bool(
            not recorded
            or (
                raw and (
                    not candidate
                    or candidate != recorded
                )
            )
        )

        if recorded and date_review_resolved(item):
            needs_review = False

        return recorded, raw, needs_review


    def memory_order(item):

        recorded, raw, review = date_details(item)

        return (
            0 if recorded and not review else 1,
            recorded or "",
            str(item.filename or "").casefold(),
            str(item.id)
        )


    media = sorted(media, key=memory_order)

    evidence = []


    for item in media:

        caption = str(item.caption or "").strip()

        caption = re.sub(
            r"^\s*English\s*:\s*",
            "",
            caption,
            flags=re.IGNORECASE
        )

        caption = re.split(
            r"(?:Tamil|தமிழ்)\s*:\s*",
            caption,
            maxsplit=1,
            flags=re.IGNORECASE
        )[0].strip()

        if not caption:
            continue

        if re.search(r"[\u0B80-\u0BFF]", caption):
            continue

        ocr = str(item.ocr_text or "")

        def extract_label(field):
            match = re.search(
                rf"^{field}:\s*(.+?)\s*\(unverified image text\)",
                ocr,
                flags=re.MULTILINE
            )
            return match.group(1).strip() if match else None

        evidence.append({
            "caption_english": caption,
            "visible_date": extract_label("visible_date"),
            "visible_location": (
                extract_label("visible_location")
                if user.gps_consent else None
            )
        })

    if not evidence:
        raise HTTPException(
            400,
            "Run image reconstruction first"
        )

    english_parts = []
    tamil_parts = []
    included_count = 0
    modes = []
    model_name = None

    try:

        # Process all available descriptions.
        # Each hosted request supports 10 images.

        for offset in range(0, len(evidence), 10):

            batch = evidence[offset:offset + 10]

            payload = {
                "style": style,
                "evidence": batch
            }

            response = await asyncio.to_thread(
                call_space,
                "/story_cpu_fallback",
                prompt=json.dumps(
                    payload,
                    ensure_ascii=False
                )
            )

            result = (
                response
                if isinstance(response, dict)
                else json.loads(response)
            )

            if result.get("engine_version") != "grounded_v2":
                raise AIProviderError(
                    "Incorrect narrative engine version"
                )

            mode = result.get("narrative_mode")

            if mode not in ('constrained_llm_selection', 'deterministic_fallback', 'immersive_scene_generation'):
                raise AIProviderError(
                    "Unverified narrative mode"
                )

            english = str(
                result.get("story_english") or ""
            ).strip()

            tamil = str(
                result.get("story_tamil") or ""
            ).strip()

            if not english:
                raise AIProviderError(
                    "Empty English narrative"
                )

            english_parts.append(english)
            tamil_parts.append(tamil)
            modes.append(mode)

            included_count += int(
                result.get("included_media_count", 0)
            )

            if result.get("model_name"):
                model_name = result["model_name"]

        missing = len(media) - included_count

        english_story = "\n\n".join(english_parts)

        tamil_complete = all(tamil_parts)

        tamil_story = "\n\n".join(
            part for part in tamil_parts if part
        )

        if missing > 0:

            english_story += (
                f"\n\nDescriptions unavailable "
                f"for {missing} media item(s)."
            )

            tamil_story += (
                f"\n\n{missing} ஊடகங்களுக்கான "
                "விளக்கங்கள் இன்னும் கிடைக்கவில்லை."
            )

        if not tamil_complete:
            tamil_story += (
                "\n\nதமிழ் மொழிபெயர்ப்பு "
                "முழுமையாகக் கிடைக்கவில்லை."
            )

        llm_used = (
            "constrained_llm_selection" in modes
        )


        # Add recorded chronology without treating
        # OCR labels as actual capture metadata.

        dated_en = []
        dated_ta = []
        review_en = []
        review_ta = []

        for item in media:

            recorded, displayed, review = date_details(item)
            name = str(item.filename or "Memory")

            if recorded and not review:

                dated_en.append(
                    f"{recorded} - {name}"
                )

                dated_ta.append(
                    f"{recorded} - {name}"
                )

            else:

                review_en.append(
                    f"{name}: Recorded date: "
                    f"{recorded or 'Unknown'}. "
                    f"Displayed date: "
                    f"{displayed or 'Unavailable'}."
                )

                review_ta.append(
                    f"{name}: பதிவு செய்யப்பட்ட தேதி: "
                    f"{recorded or 'தெரியவில்லை'}. "
                    f"படத்தில் காணப்படும் தேதி: "
                    f"{displayed or 'கிடைக்கவில்லை'}."
                )

        timeline_en = (
            "Recorded chronological timeline "
            "(not independently verified)\n\n"
            + (
                "\n".join(dated_en)
                or "No dates without unresolved issues."
            )
        )

        timeline_ta = (
            "பதிவு செய்யப்பட்ட காலவரிசை\n\n"
            + (
                "\n".join(dated_ta)
                or "உறுதிப்படுத்த வேண்டிய தேதிகள் உள்ளன."
            )
        )

        if review_en:

            timeline_en += (
                "\n\nDates requiring review\n\n"
                + "\n".join(review_en)
            )

            timeline_ta += (
                "\n\nசரிபார்க்க வேண்டிய தேதிகள்\n\n"
                + "\n".join(review_ta)
            )

        
       
        final_story = (
            "## English Memory Story\n\n"
            + english_story
            + "\n\n## தமிழ் நினைவுக் கதை\n\n"
            + tamil_story
        )

        print(
            "[STORY]",
            "engine=grounded_v2",
            "total_media=", len(media),
            "included=", included_count,
            "missing=", missing,
            "style=", style,
            "modes=", modes,
            flush=True
        )

        return {
            "story": final_story,
            "story_english": english_story,
            "story_tamil": tamil_story,
            "engine_version": "grounded_v2",
            "provider": "huggingface",
            "model": model_name,
            "llm_used": llm_used,
            "narrative_modes": modes,
            "style": style,
            "total_media_count": len(media),
            "included_media_count": included_count,
            "missing_media_count": missing,
            "verification_required": True,
            "status": (
                "completed"
                if missing == 0 and tamil_complete
                else "partial"
            )
        }

    except AIProviderError as exc:
        raise HTTPException(
            status_code=502,
            detail=str(exc)
        ) from exc

    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=(
                "Story generation failed: "
                + type(exc).__name__
            )
        ) from exc


@app.post("/api/albums/{album_id}/export/pdf")
def export_pdf(album_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    album = db.query(Album).filter(Album.id == album_id, Album.owner_id == user.id).first()
    if not album:
        raise HTTPException(status_code=404, detail="Album not found")
    output_dir = Path("exports") / user.id
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / f"{album_id}.pdf"
    generate_pdf(db, album, str(output_path))
    return FileResponse(output_path, filename=f"{album.title}.pdf", media_type="application/pdf")


@app.delete("/api/albums/{album_id}")
def delete_album(album_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    album = db.query(Album).filter(Album.id == album_id, Album.owner_id == user.id).first()
    if not album:
        raise HTTPException(status_code=404, detail="Album not found")
    db.delete(album)
    db.commit()
    return {"deleted": True}


@app.post("/api/albums/{album_id}/export/mp4")
def export_mp4(album_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    album = db.query(Album).filter(Album.id == album_id, Album.owner_id == user.id).first()
    if not album:
        raise HTTPException(status_code=404, detail="Album not found")
    output_dir = Path("exports") / user.id
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / f"{album_id}.mp4"
    try:
        generate_slideshow(db, album, str(output_path))
    except FileNotFoundError:
        raise HTTPException(status_code=503, detail="FFmpeg is not installed")
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"MP4 rendering failed: {exc}")
    return FileResponse(output_path, filename=f"{album.title}.mp4", media_type="video/mp4")


@app.get("/api/admin/stats")
def admin_stats(db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    return {
        "users": db.query(func.count(User.id)).scalar(),
        "albums": db.query(func.count(Album.id)).scalar(),
        "media": db.query(func.count(Media.id)).scalar(),
        "active_jobs": db.query(func.count(ProcessingJob.id)).filter(ProcessingJob.status.in_([ProcessingStatus.queued, ProcessingStatus.processing])).scalar(),
        "failed_jobs": db.query(func.count(ProcessingJob.id)).filter(ProcessingJob.status == ProcessingStatus.failed).scalar(),
    }


from app.services.story_export import router as story_export_router
app.include_router(story_export_router)
