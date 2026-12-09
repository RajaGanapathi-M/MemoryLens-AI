import hashlib
from datetime import datetime
from pathlib import Path

import exifread
from PIL import Image, ImageOps


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def exif_datetime(tags):
    value = tags.get("EXIF DateTimeOriginal") or tags.get("Image DateTime")
    if not value:
        return None
    try:
        return datetime.strptime(str(value), "%Y:%m:%d %H:%M:%S")
    except ValueError:
        return None


def gps_to_decimal(tags):
    def rational(value):
        try:
            return float(value.num) / float(value.den)
        except Exception:
            return float(value)

    lat = tags.get("GPS GPSLatitude")
    lat_ref = tags.get("GPS GPSLatitudeRef")
    lon = tags.get("GPS GPSLongitude")
    lon_ref = tags.get("GPS GPSLongitudeRef")
    if not lat or not lon:
        return None, None
    try:
        latitude = rational(lat.values[0]) + rational(lat.values[1]) / 60 + rational(lat.values[2]) / 3600
        longitude = rational(lon.values[0]) + rational(lon.values[1]) / 60 + rational(lon.values[2]) / 3600
        if str(lat_ref).upper().startswith("S"):
            latitude *= -1
        if str(lon_ref).upper().startswith("W"):
            longitude *= -1
        return latitude, longitude
    except Exception:
        return None, None


def extract_image_metadata(path: str):
    with open(path, "rb") as stream:
        tags = exifread.process_file(stream, details=False)
    date = exif_datetime(tags)
    latitude, longitude = gps_to_decimal(tags)
    make = str(tags.get("Image Make", "")).strip()
    model = str(tags.get("Image Model", "")).strip()
    with Image.open(path) as image:
        image = ImageOps.exif_transpose(image)
        width, height = image.size
        return {
            "captured_at": date,
            "latitude": latitude,
            "longitude": longitude,
            "camera_make": make,
            "camera_model": model,
            "width": width,
            "height": height,
        }


def create_thumbnail(path: str, output_dir: str) -> str | None:
    try:
        Path(output_dir).mkdir(parents=True, exist_ok=True)
        with Image.open(path) as image:
            image = ImageOps.exif_transpose(image)
            image.thumbnail((480, 480))
            output = Path(output_dir) / f"{Path(path).stem}-thumb.jpg"
            image.convert("RGB").save(output, "JPEG", quality=82)
            return str(output)
    except Exception:
        return None
