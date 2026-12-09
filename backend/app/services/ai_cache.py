
import hashlib
import json

from sqlalchemy import create_engine, text

from app.core.config import settings


engine = create_engine(
    str(settings.database_url),
    pool_pre_ping=True
)

MODEL_VERSION = "Qwen/Qwen3.8-27B"
PROMPT_VERSION = "v2"


# GENERATE UNIQUE CACHE KEY

def generate_cache_key(
    image_path,
    user_id,
    analysis_type="vision"
):

    hasher = hashlib.sha256()

    with open(image_path, "rb") as file:

        for chunk in iter(
            lambda: file.read(65536), b""
        ):
            hasher.update(chunk)

    context = (
        f"{user_id}:{analysis_type}:"
        f"{MODEL_VERSION}:{PROMPT_VERSION}"
    )

    hasher.update(context.encode("utf-8"))

    return hasher.hexdigest()


# RETRIEVE CACHED AI RESULT

def get_cached_result(cache_key, user_id):

    query = text("""
        UPDATE ai_cache
        SET
            hit_count = COALESCE(hit_count, 0) + 1,
            last_accessed_at = CURRENT_TIMESTAMP
        WHERE cache_key = :cache_key
        AND owner_id = :owner_id
        RETURNING result
    """)

    with engine.begin() as connection:

        result = connection.execute(
            query,
            {
                "cache_key": cache_key,
                "owner_id": str(user_id)
            }
        ).scalar_one_or_none()

    return result


# SAVE AI RESULT

def save_cached_result(
    cache_key,
    result,
    user_id,
    analysis_type="vision"
):

    if not isinstance(result, dict):
        return

    if result.get("status") != "success":
        return

    if result.get("ai_analysis_pending"):
        return

    query = text("""
        INSERT INTO ai_cache (
            cache_key,
            owner_id,
            model_name,
            analysis_type,
            result
        )
        VALUES (
            :cache_key,
            :owner_id,
            :model_name,
            :analysis_type,
            CAST(:result AS JSONB)
        )
        ON CONFLICT (cache_key)
        DO UPDATE SET
            result = EXCLUDED.result,
            updated_at = CURRENT_TIMESTAMP
        WHERE ai_cache.owner_id = EXCLUDED.owner_id
    """)

    with engine.begin() as connection:

        connection.execute(
            query,
            {
                "cache_key": cache_key,
                "owner_id": str(user_id),
                "model_name": MODEL_VERSION,
                "analysis_type": analysis_type,
                "result": json.dumps(
                    result,
                    ensure_ascii=False
                )
            }
        )


# DELETE CACHED RESULT

def delete_cached_result(cache_key, user_id):

    query = text("""
        DELETE FROM ai_cache
        WHERE cache_key = :cache_key
        AND owner_id = :owner_id
    """)

    with engine.begin() as connection:

        connection.execute(
            query,
            {
                "cache_key": cache_key,
                "owner_id": str(user_id)
            }
        )
