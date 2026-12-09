
import json
import tempfile
from pathlib import Path
from unittest.mock import patch

import httpx
from PIL import Image

from app.core.config import settings
from app.services.hosted_ai import analyze_image


root = Path("media")
root.mkdir(exist_ok=True)

sample_response = {
    "caption_english": "A green sample image.",
    "caption_tamil": "ஒரு பச்சை நிற மாதிரிப் படம்.",
    "ocr_text": "",
    "visible_date": None,
    "visible_time": None,
    "visible_location": None,
    "objects": [],
    "scene": "Sample image"
}

mock_response = httpx.Response(
    200,
    json={
        "choices": [
            {
                "message": {
                    "content": json.dumps(
                        sample_response,
                        ensure_ascii=False
                    )
                }
            }
        ]
    }
)

with tempfile.TemporaryDirectory(dir=root) as folder:

    image_path = Path(folder) / "test_image.jpg"

    Image.new(
        "RGB", (640, 480), "green"
    ).save(image_path)

    with patch.object(
        settings, "hf_token", "test-token"
    ):
        with patch(
            "httpx.Client.post",
            return_value=mock_response
        ) as api_call:

            result = analyze_image(
                str(image_path),
                settings.hf_vision_model
            )

            assert result == sample_response

            payload = api_call.call_args.kwargs["json"]

            image_url = payload["messages"][0]["content"][1]["image_url"]["url"]

            assert image_url.startswith(
                "data:image/jpeg;base64,"
            )

    print("\nVision pipeline test successful!\n")

    print(json.dumps(
        result,
        indent=4,
        ensure_ascii=False
    ))
