
import tempfile

from pathlib import Path
from PIL import Image

from app.services.ai_cache import (
    generate_cache_key,
    get_cached_result,
    save_cached_result,
    delete_cached_result
)


with tempfile.TemporaryDirectory() as folder:

    image_path = Path(folder) / "sample.jpg"

    Image.new(
        "RGB",
        (100, 100),
        color="blue"
    ).save(image_path)

    cache_key = generate_cache_key(
        image_path,
        user_id="test-user"
    )

    delete_cached_result(cache_key)

    print("Before caching:")
    print(get_cached_result(cache_key))

    result = {
        "caption_english": "A blue image",
        "caption_tamil": "ஒரு நீல நிறப் படம்",
        "provider": "mock",
        "status": "success"
    }

    save_cached_result(cache_key, result)

    print("\nAfter caching:")
    print(get_cached_result(cache_key))

    assert get_cached_result(cache_key) == result

    print("\nCACHE TEST PASSED")

    delete_cached_result(cache_key)
