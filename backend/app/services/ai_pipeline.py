import logging
import time

from pathlib import Path

from sqlalchemy.exc import SQLAlchemyError

from app.core.config import settings

from app.services.evidence_validator import (
    validate_evidence
)

from app.services.hosted_ai import (
    analyze_image,
    analyze_image_cpu,
    AIProviderError
)

from app.services.metadata_fallback import (
    extract_metadata
)

from app.services.ai_cache import (
    generate_cache_key,
    get_cached_result,
    save_cached_result
)


logger = logging.getLogger(__name__)


# =====================================================
# CONFIGURATION
# =====================================================

QUOTA_COOLDOWN_SECONDS = 1800

_quota_blocked_until = 0.0

CACHE_ANALYSIS_TYPE = "vision_v3"

AI_MODE = getattr(
    settings,
    "memorylens_mode",
    "cpu"
).strip().lower()


# =====================================================
# GPU CIRCUIT BREAKER
# =====================================================

def gpu_available():

    return time.monotonic() >= (
        _quota_blocked_until
    )


def block_gpu():

    global _quota_blocked_until

    _quota_blocked_until = (
        time.monotonic()
        + QUOTA_COOLDOWN_SECONDS
    )

    logger.warning(
        "GPU quota circuit breaker activated"
    )


def gpu_cooldown_remaining():

    return max(
        0,
        int(
            _quota_blocked_until
            - time.monotonic()
        )
    )


# =====================================================
# LOCAL METADATA FALLBACK
# =====================================================

def metadata_response(path, reason):

    result = extract_metadata(path)

    return {
        **result,
        "status": "partial",
        "source": "local_metadata",
        "cache_hit": False,
        "ai_analysis_pending": True,
        "fallback_reason": reason
    }


# =====================================================
# VALIDATE RETURNED AI EVIDENCE
# =====================================================

def validate_result(result):

    if not isinstance(result, dict):

        raise AIProviderError(
            "Invalid AI result"
        )

    original = dict(result)

    try:

        validated = validate_evidence(
            dict(result)
        )

        if isinstance(validated, dict):

            result = {
                **original,
                **validated
            }

        else:

            raise ValueError(
                "Validator returned invalid data"
            )

    except (
        TypeError,
        ValueError,
        KeyError
    ):

        logger.warning(
            "Legacy evidence validator incompatible"
        )

        result = dict(original)

        result["validation_status"] = (
            "legacy_validator_unavailable"
        )

    # Preserve actual AI response provenance.

    for key in (
        "provider",
        "model_name",
        "gpu_used",
        "source",
        "status",
        "evidence_coverage",
        "evidence_checks",
        "available_fields",
        "total_fields",
        "date_candidates",
        "time_candidates",
        "location_candidates",
        "ai_analysis_pending"
    ):

        if key in original:

            result[key] = original[key]

    # OCR evidence is never verified capture data.

    result["visible_time"] = None

    result["primary_time_verified"] = False

    result["latitude"] = None
    result["longitude"] = None

    result["confidence"] = None

    result["verification_required"] = True

    english = result.get(
        "caption_english", ""
    )

    tamil = result.get(
        "caption_tamil", ""
    )

    if (
        not isinstance(english, str)
        or not english.strip()
        or not isinstance(tamil, str)
        or not tamil.strip()
    ):

        result["status"] = "partial"

        result["ai_analysis_pending"] = True

    return result


# =====================================================
# CPU VISION FALLBACK
# =====================================================

def run_cpu_fallback(path, reason):

    try:

        logger.info(
            "Running hosted CPU vision"
        )

        result = analyze_image_cpu(
            str(path)
        )

        result = validate_result(result)

        result["fallback_reason"] = reason

        return result

    except AIProviderError as exc:

        logger.warning(
            "CPU vision unavailable: %s",
            type(exc).__name__
        )

        return metadata_response(
            path,
            "Hosted CPU vision unavailable"
        )


# =====================================================
# VERSIONED POSTGRESQL CACHE
# =====================================================

def read_ai_cache(cache_key, user_id):

    try:

        cached = get_cached_result(
            cache_key,
            user_id=user_id
        )

        if (
            isinstance(cached, dict)
            and cached.get("status") == "success"
            and cached.get("caption_english")
            and cached.get("caption_tamil")
        ):

            result = validate_result(
                cached
            )

            if result.get("status") != "success":

                return None

            result["cache_hit"] = True

            result["original_source"] = (
                cached.get("source")
            )

            result["source"] = "cache"

            return result

    except (
        SQLAlchemyError,
        OSError,
        TypeError,
        ValueError
    ):

        logger.warning(
            "AI cache read unavailable"
        )

    return None


def write_ai_cache(
    cache_key,
    result,
    user_id
):

    if result.get("status") != "success":

        return

    if result.get("ai_analysis_pending"):

        return

    if not (
        result.get("caption_english")
        and result.get("caption_tamil")
    ):

        return

    try:

        save_cached_result(
            cache_key,
            result,
            user_id=user_id
        )

        logger.info(
            "AI result saved to PostgreSQL cache"
        )

    except (
        SQLAlchemyError,
        OSError,
        TypeError,
        ValueError
    ):

        logger.warning(
            "AI cache save failed"
        )


# =====================================================
# COMPLETE IMAGE PROCESSING PIPELINE
# =====================================================

def process_image(
    image_path,
    user_id,
    allow_hosted_ai=False
):

    path = Path(image_path).resolve()

    media_root = Path("media").resolve()

    if not path.is_relative_to(media_root):

        raise AIProviderError(
            "Invalid media path"
        )

    if not path.is_file():

        raise AIProviderError(
            "Image not found"
        )

    if not user_id:

        raise AIProviderError(
            "User ID required"
        )

    # IMPORTANT:
    # Never upload a user's images without consent.

    if not allow_hosted_ai:

        return metadata_response(
            path,
            "Hosted AI consent not granted"
        )

    cache_key = None

    # STEP 1 - CHECK CACHE

    try:

        cache_key = generate_cache_key(
            path,
            user_id=user_id,
            analysis_type=CACHE_ANALYSIS_TYPE
        )

    except (
        OSError,
        ValueError,
        TypeError,
        SQLAlchemyError
    ):

        logger.warning(
            "Could not generate AI cache key"
        )

    if cache_key:

        cached = read_ai_cache(
            cache_key,
            user_id
        )

        if cached is not None:

            logger.info("AI cache hit")

            return cached

    # STEP 2 - CPU FIRST MODE

    if AI_MODE != "auto":

        result = run_cpu_fallback(
            path,
            "CPU-first processing mode"
        )

    # STEP 3 - GPU CIRCUIT BREAKER

    elif not gpu_available():

        result = run_cpu_fallback(
            path,
            "GPU quota circuit breaker active"
        )

    # STEP 4 - OPTIONAL AUTOMATIC MODE

    else:

        try:

            result = analyze_image(
                str(path)
            )

            result = validate_result(
                result
            )

            if not result.get(
                "caption_english"
            ):

                raise AIProviderError(
                    "Missing English caption"
                )

        except AIProviderError as exc:

            message = str(exc).lower()

            if "quota" in message:

                block_gpu()

                reason = (
                    "Daily ZeroGPU quota exceeded"
                )

            else:

                reason = (
                    "Primary vision unavailable"
                )

            result = run_cpu_fallback(
                path,
                reason
            )

    # STEP 5 - SAVE SUCCESSFUL CPU OR GPU RESULTS

    if cache_key:

        write_ai_cache(
            cache_key,
            result,
            user_id
        )

    return result
