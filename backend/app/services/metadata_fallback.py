
from pathlib import Path
from PIL import Image, ExifTags
from app.services.gps_extractor import extract_gps
from app.services.hosted_ai import AIProviderError


def extract_metadata(image_path):

    path = Path(image_path)

    if not path.is_file():
        raise AIProviderError("Image not found")

    try:
        with Image.open(path) as image:

            width, height = image.size

            exif = {
                ExifTags.TAGS.get(key, key): value
                for key, value in image.getexif().items()
            }

            capture_date = exif.get(
                "DateTimeOriginal"
            )

            if not capture_date:
                exif_ifd = image.getexif().get_ifd(34665)
                capture_date = exif_ifd.get(36867)

            return {
                **extract_gps(path),
                "status": "partial",
                "provider": "metadata_fallback",
                "image_format": image.format,
                "width": width,
                "height": height,
                "camera_make": str(
                    exif.get("Make", "Unknown")
                ),
                "camera_model": str(
                    exif.get("Model", "Unknown")
                ),
                "capture_date": str(
                    capture_date or "Unknown"
                ),
                "visible_location": "Unknown",
                "ocr_text": None,
                "caption_english": None,
                "caption_tamil": None,
                "ai_analysis_pending": True
            }

    except Exception as exc:
        raise AIProviderError(
            "Metadata extraction failed"
        ) from exc
