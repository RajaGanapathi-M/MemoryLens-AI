
import json

from app.services.evidence_validator import (
    validate_date,
    validate_time,
    validate_evidence
)


sample = {
    "visible_date": "06 May 2023 (Monday)",
    "visible_time": "21:38",
    "visible_location": "Hommersak, Norway"
}

result = validate_evidence(sample)

print(
    json.dumps(
        result,
        ensure_ascii=False,
        indent=4
    )
)

assert result["normalized_visible_date"] == "2023-05-06"
assert result["validated_weekday"] == "Saturday"
assert result["normalized_visible_time"] == "21:38:00"
assert result["visible_location_verified"] is False

assert validate_date("31 February 2023") is None
assert validate_date("Unknown") is None
assert validate_time("28:75") is None

print("\nALL EVIDENCE VALIDATION TESTS PASSED")
