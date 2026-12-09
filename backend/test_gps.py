
import tempfile

from pathlib import Path
from PIL import Image

from app.services.gps_extractor import (
    convert_to_decimal,
    extract_gps
)

# Synthetic GPS conversion test
assert convert_to_decimal(
    (10, 30, 0), "N", "lat"
) == 10.5

print("TEST 1: GPS conversion - PASSED")

assert convert_to_decimal(
    (10, 30, 0), "S", "lat"
) == -10.5

print("TEST 2: GPS direction - PASSED")

try:

    convert_to_decimal(
        (100, 0, 0), "N", "lat"
    )

    raise AssertionError("Invalid GPS accepted")

except ValueError:

    print("TEST 3: GPS validation - PASSED")


with tempfile.TemporaryDirectory() as folder:

    path = Path(folder) / "sample.jpg"

    Image.new("RGB", (100, 100)).save(path)

    result = extract_gps(path)

    assert result["latitude"] is None
    assert result["longitude"] is None
    assert result["location_confidence"] == 0.0

    print("TEST 4: Missing GPS handling - PASSED")


print("\nALL GPS TESTS PASSED")
