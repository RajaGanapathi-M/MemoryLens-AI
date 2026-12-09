
import tempfile
import uuid

from pathlib import Path
from unittest.mock import patch
from PIL import Image

from app.services import ai_pipeline as pipeline

from app.services.hosted_ai import AIProviderError

from app.services.ai_cache import (
    generate_cache_key,
    get_cached_result,
    delete_cached_result
)


user1 = f"test-{uuid.uuid4()}"
user2 = f"test-{uuid.uuid4()}"

media_root = Path("media").resolve()
media_root.mkdir(exist_ok=True)

sample_response = {
    "caption_english": "A blue image",
    "caption_tamil": "ஒரு நீல நிறப் படம்",
    "ocr_text": "",
    "visible_date": "Unknown",
    "visible_time": "Unknown",
    "visible_location": "Unknown"
}


with tempfile.TemporaryDirectory(
    dir=media_root
) as folder:

    image_path = Path(folder) / "sample.jpg"

    Image.new(
        "RGB",
        (200, 200),
        color="blue"
    ).save(image_path)

    key1 = generate_cache_key(image_path, user1)
    key2 = generate_cache_key(image_path, user2)

    try:

        with patch.object(
            pipeline,
            "_quota_blocked_until",
            0.0
        ), patch.object(
            pipeline,
            "analyze_image",
            return_value=sample_response
        ) as mock_ai:

            # TEST 1: USER CONSENT

            result = pipeline.process_image(
                image_path,
                user1,
                allow_hosted_ai=False
            )

            assert result["status"] == "partial"
            assert mock_ai.call_count == 0

            print("TEST 1: User consent - PASSED")

            # TEST 2: PRIMARY AI RESPONSE

            result = pipeline.process_image(
                image_path,
                user1,
                allow_hosted_ai=True
            )

            assert result["status"] == "success"
            assert result["cache_hit"] is False
            assert mock_ai.call_count == 1

            print("TEST 2: Primary AI logic - PASSED")

            # TEST 3: POSTGRESQL CACHE

            result = pipeline.process_image(
                image_path,
                user1,
                allow_hosted_ai=True
            )

            assert result["cache_hit"] is True
            assert mock_ai.call_count == 1

            print("TEST 3: PostgreSQL cache - PASSED")

            # TEST 4: USER ISOLATION

            assert get_cached_result(
                key1,
                user2
            ) is None

            print("TEST 4: User isolation - PASSED")

            # TEST 5: SIMULATE GPU QUOTA ERROR

            mock_ai.side_effect = AIProviderError(
                "Daily GPU quota exceeded"
            )

            result = pipeline.process_image(
                image_path,
                user2,
                allow_hosted_ai=True
            )

            assert result["status"] == "partial"
            assert result["ai_analysis_pending"] is True

            print("TEST 5: Metadata fallback - PASSED")

            # TEST 6: CIRCUIT BREAKER

            assert pipeline.gpu_available() is False

            previous_calls = mock_ai.call_count

            result = pipeline.process_image(
                image_path,
                user2,
                allow_hosted_ai=True
            )

            assert mock_ai.call_count == previous_calls

            print("TEST 6: Circuit breaker - PASSED")

            # TEST 7: NO INVALID CACHE

            assert get_cached_result(
                key2,
                user2
            ) is None

            print("TEST 7: Partial result protection - PASSED")

            print("\nALL 7 PIPELINE TESTS PASSED")

    finally:

        delete_cached_result(key1, user1)
        delete_cached_result(key2, user2)

        print("Test records cleaned")
