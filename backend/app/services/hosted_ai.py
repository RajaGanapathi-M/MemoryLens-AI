import asyncio
import json
import logging
import tempfile

from pathlib import Path

from PIL import Image, ImageOps
from gradio_client import Client, handle_file

from app.core.config import settings
from app.services.vision_prompt import VISION_PROMPT


logger = logging.getLogger(__name__)

SPACE_ID = "RajaGanapathi-M/memorylens-ai-engine"

MODEL_ID = "google/gemma-4-E4B-it"

CPU_MODEL_ID = "HuggingFaceTB/SmolVLM-500M-Instruct"

TRANSLATION_MODEL_ID = (
    "ai4bharat/indictrans2-en-indic-dist-200M"
)


class AIProviderError(RuntimeError):
    pass


# =====================================================
# HTTP ERROR COMPATIBILITY
# =====================================================

def check_api_response(response):

    errors = {
        400: "Invalid AI request",
        401: "Invalid API token",
        402: "Inference credits required",
        403: "Model access denied",
        404: "AI endpoint unavailable",
        429: "API rate limit exceeded",
        500: "AI provider error",
        502: "AI connection failed",
        503: "AI model unavailable",
        504: "AI provider timeout"
    }

    if not response.is_success:

        raise AIProviderError(
            f"{response.status_code}: "
            + errors.get(
                response.status_code,
                "Unknown AI error"
            )
        )


# =====================================================
# HUGGING FACE CLIENT
# =====================================================

def get_client():

    if not settings.hf_token:

        raise AIProviderError(
            "HF_TOKEN is missing"
        )

    return Client(
        SPACE_ID,
        token=settings.hf_token,
        verbose=False
    )


# =====================================================
# COMMON API REQUEST
# =====================================================

def call_space(api_name, **kwargs):

    try:

        client = get_client()

        result = client.predict(
            api_name=api_name,
            **kwargs
        )

        if isinstance(result, dict):

            return json.dumps(
                result,
                ensure_ascii=False
            )

        if not isinstance(result, str):

            raise AIProviderError(
                "Invalid AI response type"
            )

        if not result.strip():

            raise AIProviderError(
                "Empty AI response"
            )

        return result.strip()

    except AIProviderError:

        raise

    except Exception as exc:

        message = str(exc).lower()

        if "quota" in message:

            reason = "Daily ZeroGPU quota exceeded"

        elif (
            "unauthorized" in message
            or "401" in message
        ):

            reason = "Invalid Hugging Face token"

        elif (
            "403" in message
            or "forbidden" in message
        ):

            reason = "Hugging Face access denied"

        elif (
            "timeout" in message
            or "timed out" in message
        ):

            reason = "AI processing timeout"

        else:

            reason = (
                "Space API failed: "
                + type(exc).__name__
            )

        raise AIProviderError(reason) from exc


# =====================================================
# JSON RESPONSE PARSER
# =====================================================

def parse_json_response(response):

    if isinstance(response, dict):

        return dict(response)

    if not isinstance(response, str):

        raise AIProviderError(
            "Invalid JSON response type"
        )

    content = response.strip()

    if content.startswith("```"):

        content = content.split("\n", 1)[-1]

        content = content.rsplit(
            "```", 1
        )[0].strip()

    try:

        result = json.loads(content)

    except json.JSONDecodeError as exc:

        raise AIProviderError(
            "AI returned invalid JSON"
        ) from exc

    if not isinstance(result, dict):

        raise AIProviderError(
            "Expected a JSON object"
        )

    return result


# =====================================================
# SAFE LOCAL MEDIA VALIDATION
# =====================================================

def validate_media_path(image_path):

    path = Path(image_path).resolve()

    media_root = Path("media").resolve()

    if not path.is_relative_to(media_root):

        raise AIProviderError(
            "Invalid media path"
        )

    if not path.is_file():

        raise AIProviderError(
            "Image file not found"
        )

    return path


# =====================================================
# IMAGE PREPROCESSING + API REQUEST
# =====================================================

def request_image_analysis(
    image_path,
    api_name,
    prompt
):

    path = validate_media_path(image_path)

    try:

        with tempfile.TemporaryDirectory() as folder:

            cleaned_path = (
                Path(folder) / "image.jpg"
            )

            with Image.open(path) as image:

                image = ImageOps.exif_transpose(
                    image
                )

                image = image.convert("RGB")

                image.thumbnail((1800, 1800))

                # Do not send original EXIF metadata
                # to the hosted AI service.

                image.info.clear()

                image.save(
                    cleaned_path,
                    format="JPEG",
                    quality=95
                )

            response = call_space(
                api_name,
                prompt=prompt,
                image=handle_file(
                    str(cleaned_path)
                )
            )

        return parse_json_response(response)

    except AIProviderError:

        raise

    except Exception as exc:

        raise AIProviderError(
            "Image processing failed: "
            + type(exc).__name__
        ) from exc


# =====================================================
# NORMALIZE AI RESPONSE
# =====================================================

def normalize_vision_result(
    data,
    default_provider,
    default_model
):

    result = dict(data)

    original_status = result.get("status")

    for key in (
        "caption_english",
        "caption_tamil",
        "ocr_text",
        "scene",
        "event_description",
        "story_english",
        "story_tamil"
    ):

        value = result.get(key)

        result[key] = (
            value.strip()
            if isinstance(value, str)
            else ""
        )

    for key in (
        "visible_date",
        "visible_location"
    ):

        value = result.get(key)

        if isinstance(value, str):

            value = value.strip()

        if (
            not isinstance(value, str)
            or value.lower() in (
                "", "null", "none",
                "unknown", "n/a"
            )
        ):

            value = None

        result[key] = value

    if not isinstance(
        result.get("objects"), list
    ):

        result["objects"] = []

    for field in (
        "date_candidates",
        "time_candidates",
        "location_candidates"
    ):

        if not isinstance(
            result.get(field), list
        ):

            result[field] = []

    # A displayed clock is not verified capture time.

    result["visible_time"] = None

    result["primary_time_verified"] = False

    # Never promote AI-generated coordinates.

    result["latitude"] = None
    result["longitude"] = None

    result["confidence"] = None

    result["verification_required"] = True

    if result["visible_location"]:

        result["location_source"] = (
            result.get("location_source")
            or "unverified_model_label"
        )

    result["provider"] = (
        result.get("provider")
        or default_provider
    )

    result["model_name"] = (
        result.get("model_name")
        or default_model
    )

    if not isinstance(
        result.get("gpu_used"), bool
    ):

        result["gpu_used"] = None

    english = result["caption_english"]
    tamil = result["caption_tamil"]
    ocr = result["ocr_text"]

    if not english and not ocr:

        raise AIProviderError(
            "No usable image evidence returned"
        )

    complete = bool(
        english
        and tamil
        and not result.get("errors")
        and original_status not in (
            "partial", "failed", "error"
        )
    )

    result["status"] = (
        "success" if complete else "partial"
    )

    result["analysis_quality"] = (
        "basic"
        if result.get("gpu_used") is False
        else "advanced"
        if result.get("gpu_used") is True
        else "unverified"
    )

    result["source"] = (
        "cpu_vision"
        if result.get("gpu_used") is False
        else "hosted_ai"
    )

    result["cache_hit"] = False

    result["ai_analysis_pending"] = (
        not complete
    )

    checks = {
        "visual_caption": bool(english),
        "ocr_text": bool(ocr),
        "displayed_date": bool(
            result["visible_date"]
        ),
        "displayed_location": bool(
            result["visible_location"]
        ),
        "primary_time_verified": False
    }

    result["evidence_checks"] = checks

    result["available_fields"] = sum(
        checks.values()
    )

    result["total_fields"] = len(checks)

    result["evidence_coverage"] = round(
        sum(checks.values()) / len(checks) * 100,
        2
    )

    return result


# =====================================================
# LEGACY GENERATE RESPONSE API
# =====================================================

def generate_response(prompt, image_path=None):

    return call_space(
        "/generate",
        prompt=prompt,
        image=(
            handle_file(str(image_path))
            if image_path else None
        )
    )


# =====================================================
# AUTOMATIC VISION ENDPOINT
# =====================================================

def analyze_image(
    image_path: str,
    model: str = MODEL_ID
):

    prompt = VISION_PROMPT + """
Return valid JSON only.
Keep English and Tamil descriptions concise.
Displayed information is not capture metadata.
Do not guess missing information.
"""

    result = request_image_analysis(
        image_path,
        "/generate",
        prompt
    )

    return normalize_vision_result(
        result,
        "hosted_vision",
        model
    )


# =====================================================
# CPU VISION ENDPOINT
# =====================================================

def analyze_image_cpu(image_path):

    result = request_image_analysis(
        image_path,
        "/vision_cpu",
        VISION_PROMPT
    )

    result["gpu_used"] = False

    return normalize_vision_result(
        result,
        "cpu_fallback",
        CPU_MODEL_ID
    )


# =====================================================
# ENGLISH TO TAMIL TRANSLATION
# =====================================================

def translate_text(english_text):

    if not isinstance(english_text, str):

        raise AIProviderError(
            "Expected English text"
        )

    if not english_text.strip():

        return ""

    return call_space(
        "/translate_tamil",
        english_text=english_text
    )


# =====================================================
# LEGACY BILINGUAL STORY ENDPOINT
# =====================================================

def generate_cpu_story(prompt):

    if not isinstance(prompt, str):

        prompt = json.dumps(
            prompt,
            ensure_ascii=False
        )

    return call_space(
        "/story_cpu",
        prompt=prompt
    )


# =====================================================
# STRUCTURED MEMORY EVIDENCE
# =====================================================

def prepare_story_evidence(evidence):

    if isinstance(evidence, str):

        try:

            evidence = json.loads(evidence)

        except json.JSONDecodeError:

            return []

    items = []

    def visit(value, depth=0):

        if depth > 10 or len(items) >= 100:

            return

        if isinstance(value, list):

            for item in value:

                visit(item, depth + 1)

        elif isinstance(value, dict):

            caption = (
                value.get("caption_english")
                or value.get("caption")
                or value.get("description")
            )

            if isinstance(caption, dict):

                caption = (
                    caption.get("english")
                    or caption.get(
                        "caption_english"
                    )
                )

            if (
                isinstance(caption, str)
                and caption.strip()
            ):

                caption = caption.strip()

                if caption.startswith("{"):

                    try:

                        nested = json.loads(caption)

                        caption = nested.get(
                            "caption_english", ""
                        )

                    except (
                        ValueError, AttributeError
                    ):

                        caption = ""

                if (
                    isinstance(caption, str)
                    and caption.strip()
                ):

                    items.append({
                        "caption_english": (
                            caption.strip()[:800]
                        ),
                        "visible_date": (
                            value.get("visible_date")
                        ),
                        "visible_location": (
                            value.get(
                                "visible_location"
                            )
                        ),
                        "visible_time": None
                    })

            for key, child in value.items():

                if key not in (
                    "caption",
                    "caption_english",
                    "description"
                ) and isinstance(
                    child, (dict, list)
                ):

                    visit(child, depth + 1)

    visit(evidence)

    unique = []

    seen = set()

    for item in items:

        key = json.dumps(
            item,
            ensure_ascii=False,
            sort_keys=True
        )

        if key not in seen:

            seen.add(key)

            unique.append(item)

    return unique


# =====================================================
# GPU-INDEPENDENT BILINGUAL STORY
# =====================================================

# =====================================================
# FAST BILINGUAL MEMORY STORY ENGINE
# Reuse existing AI-generated captions
# =====================================================

def generate_evidence_story(evidence):

    import re

    def text(value):

        return (
            value.strip()
            if isinstance(value, str)
            else ""
        )

    # Separate English and Tamil captions

    def split_caption(value):

        if isinstance(value, dict):

            return (
                text(
                    value.get("english")
                    or value.get("caption_english")
                ),
                text(
                    value.get("tamil")
                    or value.get("caption_tamil")
                )
            )

        value = text(value)

        value = re.sub(
            r"^\s*English\s*:\s*",
            "",
            value,
            flags=re.IGNORECASE
        )

        parts = re.split(
            r"(?:தமிழ்|Tamil)\s*:\s*",
            value,
            maxsplit=1,
            flags=re.IGNORECASE
        )

        english = parts[0].strip()

        tamil = (
            parts[1].strip()
            if len(parts) == 2
            else ""
        )

        return english, tamil

    # Reject obvious repeated Tamil output

    def usable_tamil(value):

        words = re.findall(
            r"[\u0B80-\u0BFF]+",
            value
        )

        if not words or "\ufffd" in value:
            return False

        for n in (1, 2, 3, 4):

            for i in range(
                len(words) - 3 * n + 1
            ):

                if (
                    words[i:i+n]
                    == words[i+n:i+2*n]
                    == words[i+2*n:i+3*n]
                ):

                    return False

        return True

    # Parse structured evidence

    if isinstance(evidence, str):

        try:

            evidence = json.loads(evidence)

        except json.JSONDecodeError as exc:

            raise AIProviderError(
                "Structured story evidence is required"
            ) from exc

    rows = []

    seen = set()

    def visit(value, depth=0):

        if depth > 10:
            return

        if isinstance(value, list):

            for item in value:
                visit(item, depth + 1)

        elif isinstance(value, dict):

            raw = (
                value.get("caption_english")
                or value.get("caption")
                or value.get("description")
            )

            english, embedded_tamil = split_caption(
                raw
            )

            tamil = (
                text(value.get("caption_tamil"))
                or embedded_tamil
            )

            if english and not re.search(
                r"[\u0B80-\u0BFF]",
                english
            ):

                key = (english, tamil)

                if key not in seen:

                    seen.add(key)

                    rows.append(
                        (english, tamil)
                    )

            for key, child in value.items():

                if key not in (
                    "caption",
                    "caption_english",
                    "caption_tamil",
                    "description"
                ):

                    if isinstance(
                        child, (dict, list)
                    ):

                        visit(child, depth + 1)

    visit(evidence)

    if not rows:

        raise AIProviderError(
            "No usable English image captions available"
        )

    # =================================================
    # ACTUAL LLM STORY GENERATION
    # =================================================

    narrative_evidence = [
        {
            "caption_english": english
        }
        for english, tamil in rows
    ]

    try:

        payload = {
            "style": "Diary",
            "evidence": narrative_evidence[:10]
        }

        response = call_space(
            "/story_cpu_fallback",
            prompt=json.dumps(
                payload,
                ensure_ascii=False
            )
        )

        result = parse_json_response(response)

        english_story = result.get(
            "story_english", ""
        )

        tamil_story = result.get(
            "story_tamil", ""
        )

        if (
            result.get("story_method")
            != "llm_narrative"
        ):

            raise AIProviderError(
                "Narrative model not active"
            )

        if not english_story.strip():

            raise AIProviderError(
                "Empty generated narrative"
            )

        if not usable_tamil(tamil_story):

            tamil_story = (
                "தமிழ் கதை மொழிபெயர்ப்பு "
                "தற்போது கிடைக்கவில்லை."
            )

        scope_note = ""

        if len(narrative_evidence) > 10:

            scope_note = (
                "\n\nNarrative covers the first "
                "10 available descriptions."
            )

        return (
            "## English Memory Story\n\n"
            + english_story.strip()
            + scope_note
            + "\n\n## தமிழ் நினைவுக் கதை\n\n"
            + tamil_story.strip()
        )

    except Exception as exc:

        logger.warning(
            "LLM narrative unavailable: %s",
            type(exc).__name__
        )

        # Continue with existing caption-based
        # fallback instead of crashing.

    # Build separate bilingual sections

    english_parts = []
    tamil_parts = []

    for index, (english, tamil) in enumerate(
        rows, start=1
    ):

        english_parts.append(
            f"Image {index}: {english}"
        )

        if usable_tamil(tamil):

            tamil_parts.append(
                f"படம் {index}: {tamil}"
            )

        else:

            tamil_parts.append(
                f"படம் {index}: "
                "தமிழ் விளக்கம் கிடைக்கவில்லை."
            )

    # Do not invent capture metadata

    english_parts.append(
        "Capture dates and locations are not "
        "inferred from image descriptions."
    )

    tamil_parts.append(
        "பட விளக்கங்களிலிருந்து புகைப்படம் "
        "எடுக்கப்பட்ட தேதியோ இடமோ "
        "ஊகிக்கப்படவில்லை."
    )

    english_story = (
    "Caption-based summary "
    "(LLM narrative unavailable).\n\n"
    + "\n\n".join(english_parts)
    )

    tamil_story = "\n\n".join(
        tamil_parts
    )

    return (
        "## English Memory Story\n\n"
        + english_story
        + "\n\n## தமிழ் நினைவுக் கதை\n\n"
        + tamil_story
    )




# =====================================================
# ASYNC STORY SERVICE
# =====================================================

async def generate_hosted_story(evidence):

    return await asyncio.to_thread(
        generate_evidence_story,
        evidence
    )
