
import time
import json
import tempfile
import traceback

from pathlib import Path
from PIL import Image, ImageDraw

from app.services.hosted_ai import analyze_image_cpu


media_root = Path("media").resolve()
media_root.mkdir(exist_ok=True)

with tempfile.TemporaryDirectory(
    dir=media_root
) as folder:

    path = Path(folder) / "test_vision.png"

    image = Image.new(
        "RGB", (400, 300), "white"
    )

    draw = ImageDraw.Draw(image)

    draw.rectangle(
        (50, 50, 200, 200),
        fill="blue"
    )

    draw.ellipse(
        (250, 80, 350, 180),
        fill="red"
    )

    image.save(path)

    start = time.perf_counter()

    try:

        print("Connecting to CPU vision model...")
        print("Endpoint: /vision_cpu")

        result = analyze_image_cpu(str(path))

        print("\nMODEL RESPONSE:")

        print(json.dumps(
            result,
            ensure_ascii=False,
            indent=4
        ))

        assert result.get("caption_english")
        assert result.get("status") == "success"

        print(
            "\nProcessing time:",
            round(time.perf_counter() - start, 2),
            "seconds"
        )

        print("\nCPU VISION TEST PASSED")

    except Exception:

        print("\nCPU VISION TEST FAILED")
        traceback.print_exc()

