
import re

from datetime import datetime


def validate_date(value):

    if not isinstance(value, str):
        return None

    value = value.strip()

    # Remove an optional weekday supplied by AI
    value = re.sub(
        r"\s*\((Monday|Tuesday|Wednesday|Thursday|"
        r"Friday|Saturday|Sunday)\)$",
        "",
        value,
        flags=re.IGNORECASE
    )

    formats = [
        "%Y-%m-%d",
        "%d %B %Y",
        "%d %b %Y",
        "%B %d, %Y",
        "%b %d, %Y"
    ]

    for date_format in formats:

        try:

            date = datetime.strptime(
                value,
                date_format
            )

            return {
                "date": date.date().isoformat(),
                "weekday": date.strftime("%A")
            }

        except ValueError:
            continue

    return None


def validate_time(value):

    if not isinstance(value, str):
        return None

    formats = [
        "%H:%M",
        "%H:%M:%S",
        "%I:%M %p",
        "%I:%M%p"
    ]

    for time_format in formats:

        try:

            parsed = datetime.strptime(
                value.strip(),
                time_format
            )

            return parsed.strftime("%H:%M:%S")

        except ValueError:
            continue

    return None


def validate_evidence(result):

    if not isinstance(result, dict):
        raise ValueError("Invalid AI evidence")

    result = dict(result)

    date_info = validate_date(
        result.get("visible_date")
    )

    result["normalized_visible_date"] = (
        date_info["date"] if date_info else None
    )

    result["validated_weekday"] = (
        date_info["weekday"] if date_info else None
    )

    result["normalized_visible_time"] = validate_time(
        result.get("visible_time")
    )

    # AI-extracted text is not verified GPS metadata
    result["visible_location_verified"] = False

    # Do not treat visible dates as actual capture dates
    result["visible_date_is_capture_date"] = False

    return result
