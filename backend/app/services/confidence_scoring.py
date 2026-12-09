
from app.services.event_clustering import (
    get_capture_timestamp
)

from app.services.intelligent_clustering import (
    get_gps
)


def calculate_event_confidence(
    cluster,
    evidence_by_id=None
):

    if not cluster:
        return 0.0

    evidence_by_id = evidence_by_id or {}

    total = len(cluster)

    dated_count = 0
    gps_count = 0

    for item in cluster:

        timestamp = get_capture_timestamp(item)

        if timestamp is not None:
            dated_count += 1

        evidence = evidence_by_id.get(
            item.id, {}
        )

        if get_gps(evidence) is not None:
            gps_count += 1

    time_score = dated_count / total
    gps_score = gps_count / total

    confidence = (
        0.70 * time_score
        + 0.30 * gps_score
    )

    return round(confidence, 4)


def confidence_label(score):

    if score >= 0.80:
        return "High"

    if score >= 0.50:
        return "Medium"

    if score > 0:
        return "Low"

    return "Unknown"
