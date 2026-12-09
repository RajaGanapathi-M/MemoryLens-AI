
from datetime import datetime
from types import SimpleNamespace

from app.services.confidence_scoring import (
    calculate_event_confidence,
    confidence_label
)


photo1 = SimpleNamespace(
    id="photo1",
    original_timestamp=datetime(
        2026, 12, 5, 10, 0
    )
)

photo2 = SimpleNamespace(
    id="photo2",
    original_timestamp=None
)

evidence = {
    "photo1": {
        "latitude": 10.0,
        "longitude": 78.0,
        "location_source": "exif_gps"
    }
}

assert calculate_event_confidence(
    [photo1], evidence
) == 1.0

print("TEST 1: Date and GPS - PASSED")

assert calculate_event_confidence(
    [photo1]
) == 0.7

print("TEST 2: Date only - PASSED")

assert calculate_event_confidence(
    [photo2]
) == 0.0

print("TEST 3: Missing evidence - PASSED")

assert calculate_event_confidence(
    [photo1, photo2], evidence
) == 0.5

print("TEST 4: Mixed evidence - PASSED")

assert calculate_event_confidence([]) == 0.0

print("TEST 5: Empty event - PASSED")

assert confidence_label(1.0) == "High"
assert confidence_label(0.7) == "Medium"
assert confidence_label(0.3) == "Low"
assert confidence_label(0.0) == "Unknown"

print("TEST 6: Confidence labels - PASSED")

print("\nALL CONFIDENCE TESTS PASSED")
