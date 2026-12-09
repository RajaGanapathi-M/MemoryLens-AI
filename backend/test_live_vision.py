
import json
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw

from app.core.config import settings
from app.services.hosted_ai import (
    analyze_image,
    AIProviderError
)

root = Path("media")
root.mkdir(exist_ok=True)

with tempfile.TemporaryDirectory(dir=root) as folder:

    image_path = Path(folder) / "sample_test.jpg"

    image = Image.new("RGB", (800, 500), "white")
    draw = ImageDraw.Draw(image)

    draw.rectangle(
        (50, 50, 750, 450),
        outline="green",
        width=5
    )

    draw.text(
        (100, 100),
        "Date: 06 May 2023",
        fill="black",
        font_size=32
    )

    draw.text(
        (100, 180),
        "Time: 21:38",
        fill="black",
        font_size=32
    )

    draw.text(
        (100, 260),
        "Location: Public Park",
        fill="black",
        font_size=32
    )

    image.save(image_path)

    print("Model:", settings.hf_vision_model)
    print("Sending sample image to AI...", flush=True)

    try:
        result = analyze_image(
            str(image_path),
            settings.hf_vision_model
        )

        print("\nLive AI inference successful!\n")

        print(json.dumps(
            result,
            indent=4,
            ensure_ascii=False
        ))

    except AIProviderError as exc:
        print("Provider error:", str(exc))

    except Exception as exc:
        print("Error type:", type(exc).__name__)
