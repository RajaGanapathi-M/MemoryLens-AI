
import math
import re
import wave
import struct
import shutil
import tempfile
import subprocess
import unicodedata
import threading

from pathlib import Path
from typing import Literal

import imageio_ffmpeg

from PIL import Image, ImageOps
from gtts import gTTS

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, StrictBool
from sqlalchemy.orm import Session
from starlette.background import BackgroundTask

from app.database import get_db
from app.models import Album, Media, User
from app.core.security import get_current_user

router = APIRouter(tags=["Story Exports"])

SAMPLE_RATE = 24000
PAUSE_SECONDS = 0.18
MAX_AUDIO_SECONDS = 600

export_lock = threading.BoundedSemaphore(1)


class ExportRequest(BaseModel):

    text: str = Field(
        min_length=1,
        max_length=12000
    )

    language: Literal["en", "ta"] = "en"

    format: Literal["mp3", "mp4"] = "mp3"

    consent: StrictBool = False

    background_music: StrictBool = True


# =========================================
# FFMPEG EXECUTION
# =========================================

def ffmpeg_run(args, folder):

    subprocess.run(
        [
            imageio_ffmpeg.get_ffmpeg_exe(),
            "-hide_banner",
            "-loglevel", "error",
            "-y",
            *args
        ],
        cwd=str(folder),
        capture_output=True,
        check=True,
        timeout=300
    )


# =========================================
# SENTENCE SEGMENTATION
# =========================================

def split_story(text):

    paragraphs = re.split(
        r"\n\s*\n",
        text.strip()
    )

    segments = []

    for paragraph_id, paragraph in enumerate(paragraphs):

        sentences = re.split(
            r"(?<=[.!?])\s+|\n+",
            paragraph.strip()
        )

        for sentence in sentences:

            sentence = sentence.strip()

            if sentence:

                segments.append({
                    "text": sentence,
                    "paragraph": paragraph_id
                })

    if not segments:
        raise HTTPException(400, "Story is empty")

    if len(segments) > 80:
        raise HTTPException(
            422,
            "Story export supports up to 80 sentences"
        )

    return segments


# =========================================
# BILINGUAL CAPTION MATCHING
# =========================================

def tokenize(text):

    text = unicodedata.normalize(
        "NFKC",
        text.lower()
    )

    cleaned = "".join(
        char if unicodedata.category(char)[0]
        in ("L", "M", "N")
        else " "
        for char in text
    )

    stopwords = {
        "the", "and", "this", "that", "there",
        "with", "from", "image", "picture",
        "photograph", "shows", "english", "tamil",
        "background", "scene"
    }

    return {
        word for word in cleaned.split()
        if len(word) >= 3
        and word not in stopwords
    }


def match_photos(segments, photos):

    if not photos:
        return []

    def words(text):

        return tokenize(text) - {
            "photo", "photos", "memory",
            "memories", "collection",
            "\u0ba4\u0bae\u0bbf\u0bb4\u0bcd"
        }

    def grams(tokens):

        result = set()

        for token in tokens:

            for i in range(len(token) - 3):

                result.add(token[i:i+4])

        return result

    documents = []

    for item in photos:

        tokens = words(item.caption or "")

        documents.append(
            (tokens, grams(tokens))
        )

    def find_match(text):

        query = words(text)
        query_grams = grams(query)

        candidates = []

        for index, (doc, doc_grams) in enumerate(documents):

            common_words = query & doc
            common_grams = query_grams & doc_grams

            word_score = len(common_words) / max(
                1, min(len(query), len(doc))
            )

            gram_score = len(common_grams) / max(
                1, min(len(query_grams), len(doc_grams))
            )

            score = (
                0.65 * word_score
                + 0.35 * gram_score
            )

            evidence = (
                len(common_words) >= 2
                or len(common_grams) >= 6
            )

            candidates.append(
                (score, evidence, index)
            )

        candidates.sort(
            key=lambda item: item[0],
            reverse=True
        )

        score, evidence, index = candidates[0]

        second = (
            candidates[1][0]
            if len(candidates) > 1
            else 0
        )

        if (
            evidence
            and score >= 0.20
            and score - second >= 0.06
        ):
            return index

        return None

    paragraph_text = {}

    for segment in segments:

        key = segment["paragraph"]

        paragraph_text[key] = (
            paragraph_text.get(key, "")
            + " "
            + segment["text"]
        )

    paragraph_matches = {
        key: find_match(text)
        for key, text in paragraph_text.items()
    }

    selections = []

    for index, segment in enumerate(segments):

        match = find_match(
            segment["text"]
        )

        if match is None:

            match = paragraph_matches.get(
                segment["paragraph"]
            )

        # Never stay on the previous photo forever.
        # Unmatched narration uses ordered album photos.

        if match is None:

            match = min(
                len(photos) - 1,
                index * len(photos)
                // max(1, len(segments))
            )

        selections.append(match)

    return selections


# =========================================
# PREPARE HD PHOTO FRAMES
# =========================================

def prepare_photos(photos, folder):

    root = Path("media").resolve()

    frames = []

    for index, item in enumerate(photos):

        prepared = False

        for value in [
            item.local_path,
            item.thumbnail_key
        ]:

            if not value:
                continue

            candidate = Path(value).resolve()

            if not candidate.is_relative_to(root):
                continue

            if not candidate.is_file():
                continue

            try:

                with Image.open(candidate) as original:

                    image = ImageOps.exif_transpose(
                        original
                    ).convert("RGB")

                    image = ImageOps.contain(
                        image,
                        (1280, 720)
                    )

                    canvas = Image.new(
                        "RGB",
                        (1280, 720),
                        (18, 28, 40)
                    )

                    canvas.paste(
                        image,
                        (
                            (1280 - image.width) // 2,
                            (720 - image.height) // 2
                        )
                    )

                    name = f"photo_{index:04d}.jpg"

                    canvas.save(
                        folder / name,
                        quality=95
                    )

                frames.append(name)

                prepared = True

                break

            except (OSError, ValueError):
                continue

        if not prepared:
            raise HTTPException(
                422,
                "An album photo is missing or unreadable"
            )

    return frames


# =========================================
# SENTENCE LEVEL VOICE GENERATION
# =========================================

def create_narration(segments, language, folder):

    timings = []

    total_frames = 0

    pause_frames = int(
        SAMPLE_RATE * PAUSE_SECONDS
    )

    with wave.open(
        str(folder / "narration.wav"),
        "wb"
    ) as combined:

        combined.setnchannels(1)
        combined.setsampwidth(2)
        combined.setframerate(SAMPLE_RATE)

        for index, segment in enumerate(segments):

            print(
                f"Narration {index + 1}/{len(segments)}",
                flush=True
            )

            mp3_name = f"voice_{index:03d}.mp3"
            wav_name = f"voice_{index:03d}.wav"

            gTTS(
                text=segment["text"],
                lang=language,
                slow=False,
                timeout=(10, 30)
            ).save(
                str(folder / mp3_name)
            )

            ffmpeg_run([
                "-i", mp3_name,
                "-ac", "1",
                "-ar", str(SAMPLE_RATE),
                "-c:a", "pcm_s16le",
                wav_name
            ], folder)

            with wave.open(
                str(folder / wav_name),
                "rb"
            ) as audio:

                frames = audio.getnframes()

                if frames <= 0:
                    raise RuntimeError("Empty narration segment")

                raw = audio.readframes(frames)

            silence = (
                pause_frames
                if index < len(segments) - 1
                else 0
            )

            length = frames + silence

            if (
                total_frames + length
                > MAX_AUDIO_SECONDS * SAMPLE_RATE
            ):
                raise HTTPException(
                    422,
                    "Narration exceeds 10 minutes"
                )

            start = total_frames / SAMPLE_RATE

            combined.writeframesraw(raw)

            combined.writeframesraw(
                b"\x00\x00" * silence
            )

            total_frames += length

            timings.append({
                "start": start,
                "duration": length / SAMPLE_RATE
            })

            (folder / mp3_name).unlink()
            (folder / wav_name).unlink()

    return timings, total_frames / SAMPLE_RATE


# =========================================
# ORIGINAL AMBIENT BACKGROUND MUSIC
# =========================================

def create_background_music(folder):

    # Original synthetic ambient chord progression.
    # No downloaded or copyrighted recording.

    chords = [
        (130.81, 164.81, 196.00),
        (110.00, 130.81, 164.81),
        (87.31, 130.81, 174.61),
        (98.00, 146.83, 196.00)
    ]

    chord_duration = 4

    samples = bytearray()

    for chord in chords:

        for index in range(
            SAMPLE_RATE * chord_duration
        ):

            t = index / SAMPLE_RATE

            envelope = max(
                0,
                min(
                    1,
                    t / 0.8,
                    (chord_duration - t) / 0.8
                )
            )

            signal = sum(
                math.sin(2 * math.pi * freq * t)
                for freq in chord
            ) / len(chord)

            sample = int(
                signal * envelope * 0.10 * 32767
            )

            samples.extend(
                struct.pack("<h", sample)
            )

    with wave.open(
        str(folder / "music.wav"),
        "wb"
    ) as audio:

        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(SAMPLE_RATE)
        audio.writeframes(samples)


# =========================================
# NARRATION AND MUSIC MIXING
# =========================================

def mix_audio(folder, duration, enabled):

    if enabled:

        create_background_music(folder)

        fade_duration = min(1.5, duration / 2)
        fade_start = duration - fade_duration

        filters = (
            "[0:a]volume=0.90[voice];"
            "[1:a]volume=0.55,"
            f"afade=t=out:st={fade_start}:"
            f"d={fade_duration}[music];"
            "[voice][music]"
            "amix=inputs=2:duration=first:"
            "dropout_transition=0:normalize=0[out]"
        )

        ffmpeg_run([
            "-i", "narration.wav",
            "-stream_loop", "-1",
            "-i", "music.wav",
            "-filter_complex", filters,
            "-map", "[out]",
            "-t", f"{duration:.6f}",
            "-ar", str(SAMPLE_RATE),
            "-c:a", "pcm_s16le",
            "mixed.wav"
        ], folder)

    else:

        shutil.copy2(
            folder / "narration.wav",
            folder / "mixed.wav"
        )


# =========================================
# SYNCHRONIZED VIDEO RENDERING
# =========================================

def build_video_plan(
    photo_count,
    selections,
    timings,
    duration
):

    if photo_count < 1:
        raise ValueError("No photos available")

    if len(selections) != len(timings):
        raise ValueError("Invalid sentence timing")

    if not timings:
        raise ValueError("No narration timings")

    fps = 25
    max_hold = 10 * fps

    total = round(duration * fps)

    if total < 1:
        raise ValueError("Invalid video duration")

    cursor = 0
    last = None
    held = 0

    seen = set()
    plan = []

    def next_photo(previous):

        for offset in range(1, photo_count):

            candidate = (
                previous + offset
            ) % photo_count

            if candidate not in seen:

                return candidate

        return (previous + 1) % photo_count

    for index, (selected, timing) in enumerate(
        zip(selections, timings)
    ):

        end = round(
            (
                timing["start"]
                + timing["duration"]
            ) * fps
        )

        if index == len(timings) - 1:

            end = total

        end = min(total, end)

        remaining = max(0, end - cursor)

        while remaining:

            chosen = int(selected)

            if not 0 <= chosen < photo_count:
                raise ValueError("Invalid photo index")

            if (
                photo_count > 1
                and chosen == last
                and held >= max_hold
            ):

                chosen = next_photo(last)

            if photo_count == 1:

                capacity = remaining

            elif chosen == last:

                capacity = max_hold - held

            else:

                capacity = max_hold

            length = min(
                remaining,
                capacity
            )

            if length <= 0:
                raise ValueError("Invalid scene duration")

            if plan and plan[-1][0] == chosen:

                plan[-1] = (
                    chosen,
                    plan[-1][1] + length
                )

            else:

                plan.append(
                    (chosen, length)
                )

            held = (
                held + length
                if chosen == last
                else length
            )

            last = chosen

            seen.add(chosen)

            cursor += length
            remaining -= length

    return plan


def render_video(
    folder,
    frames,
    selections,
    timings,
    duration
):

    plan = build_video_plan(
        len(frames),
        selections,
        timings,
        duration
    )

    if not plan:
        raise RuntimeError("Empty video scene plan")

    slides = []

    for photo_index, frame_count in plan:

        frame = frames[photo_index]

        seconds = frame_count / 25

        slides.append(
            f"file '{frame}'"
        )

        slides.append(
            f"duration {seconds:.6f}"
        )

    slides.append(
        f"file '{frames[plan[-1][0]]}'"
    )

    (folder / "slides.txt").write_text(
        "\n".join(slides),
        encoding="utf-8"
    )

    print(
        "VIDEO SCENES:", len(plan),
        "UNIQUE PHOTO INDEXES:",
        len(set(item[0] for item in plan)),
        "MAX PHOTO HOLD:",
        max(item[1] for item in plan) / 25,
        "seconds",
        flush=True
    )

    ffmpeg_run([
        "-f", "concat",
        "-safe", "1",
        "-i", "slides.txt",
        "-i", "mixed.wav",
        "-map", "0:v:0",
        "-map", "1:a:0",
        "-vf",
        "fps=25,tpad=stop_mode=clone:stop_duration=1",
        "-c:v", "libx264",
        "-preset", "fast",
        "-crf", "21",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "128k",
        "-t", f"{duration:.6f}",
        "-movflags", "+faststart",
        "story.mp4"
    ], folder)


# =========================================
# AUTHENTICATED EXPORT API
# =========================================

@router.post("/api/albums/{album_id}/story/export")
def export_story(

    album_id: str,

    payload: ExportRequest,

    db: Session = Depends(get_db),

    user: User = Depends(get_current_user)

):

    album = db.query(Album).filter(
        Album.id == album_id,
        Album.owner_id == user.id
    ).first()

    if not album:
        raise HTTPException(404, "Album not found")

    if not payload.consent or not user.cloud_ai_consent:

        raise HTTPException(
            403,
            "Online narration consent required"
        )

    segments = split_story(payload.text)

    photos = []

    if payload.format == "mp4":

        photos = db.query(Media).filter(
            Media.album_id == album_id,
            Media.owner_id == user.id,
            Media.media_type == "image"
        ).order_by(
            Media.original_timestamp.asc().nullslast(),
            Media.id
        ).limit(101).all()

        if not 1 <= len(photos) <= 100:

            raise HTTPException(
                422,
                "Video export requires 1 to 100 photos"
            )

    if not export_lock.acquire(blocking=False):

        raise HTTPException(
            429,
            "Another story export is in progress"
        )

    folder = None

    try:

        folder = Path(
            tempfile.mkdtemp(
                prefix="memorylens_advanced_"
            )
        )

        if payload.format == "mp4":

            frames = prepare_photos(
                photos,
                folder
            )

            selections = match_photos(
                segments,
                photos
            )

        timings, duration = create_narration(
            segments,
            payload.language,
            folder
        )

        mix_audio(
            folder,
            duration,
            payload.background_music
        )

        if payload.format == "mp3":

            ffmpeg_run([
                "-i", "mixed.wav",
                "-c:a", "libmp3lame",
                "-b:a", "128k",
                "story.mp3"
            ], folder)

        else:

            render_video(
                folder,
                frames,
                selections,
                timings,
                duration
            )

        output = folder / f"story.{payload.format}"

        if not output.is_file() or not output.stat().st_size:

            raise RuntimeError("Empty export file")

        print(
            "STORY EXPORT COMPLETED:",
            payload.format,
            "Sentences:", len(segments),
            "Duration:", round(duration, 2),
            "Music:", payload.background_music,
            flush=True
        )

        return FileResponse(
            str(output),
            media_type=(
                "audio/mpeg"
                if payload.format == "mp3"
                else "video/mp4"
            ),
            filename=(
                f"memory-story-{payload.language}."
                f"{payload.format}"
            ),
            headers={
                "Cache-Control": "private, no-store"
            },
            background=BackgroundTask(
                shutil.rmtree,
                folder,
                ignore_errors=True
            )
        )

    except HTTPException:

        if folder is not None:
            shutil.rmtree(folder, ignore_errors=True)

        raise

    except Exception as exc:

        if folder is not None:
            shutil.rmtree(folder, ignore_errors=True)

        print(
            "STORY EXPORT FAILED:",
            type(exc).__name__,
            flush=True
        )

        raise HTTPException(
            502,
            "Story export failed: " +
            type(exc).__name__
        ) from exc

    finally:

        export_lock.release()
