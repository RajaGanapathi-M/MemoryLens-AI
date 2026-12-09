
import math

from PIL import Image


def convert_to_decimal(values, reference, axis):

    if isinstance(reference, bytes):
        reference = reference.decode("ascii")

    reference = str(reference).strip().upper()

    allowed = ("N", "S") if axis == "lat" else ("E", "W")
    limit = 90 if axis == "lat" else 180

    if reference not in allowed:
        raise ValueError("Invalid GPS reference")

    degrees, minutes, seconds = map(float, values)

    if not all(
        math.isfinite(v)
        for v in (degrees, minutes, seconds)
    ):
        raise ValueError("Invalid GPS values")

    if not (
        0 <= degrees <= limit
        and 0 <= minutes < 60
        and 0 <= seconds < 60
    ):
        raise ValueError("Invalid GPS coordinates")

    decimal = (
        degrees
        + minutes / 60
        + seconds / 3600
    )

    if decimal > limit:
        raise ValueError("GPS coordinate out of range")

    if reference in ("S", "W"):
        decimal = -decimal

    return round(decimal, 6)


def extract_gps(image_path):

    result = {
        "latitude": None,
        "longitude": None,
        "location_source": "unknown",
        "location_confidence": 0.0,
        "location_verified": False
    }

    try:

        with Image.open(image_path) as image:

            exif = image.getexif()

            # EXIF GPS information directory
            gps = exif.get_ifd(34853)

            if not gps:
                return result

            latitude = convert_to_decimal(
                gps[2], gps[1], "lat"
            )

            longitude = convert_to_decimal(
                gps[4], gps[3], "lon"
            )

            result.update({
                "latitude": latitude,
                "longitude": longitude,
                "location_source": "exif_gps",
                "location_confidence": 0.80,
                "location_verified": False
            })

    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        AttributeError,
        ZeroDivisionError
    ):
        return result

    return result
