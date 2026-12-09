
import logging

from pathlib import Path

from app.services.gps_extractor import extract_gps

from app.services.intelligent_clustering import (
    generate_image_hash
)

logger = logging.getLogger(__name__)


def collect_event_evidence(media_items):

    evidence_by_id = {}

    media_root = Path("media").resolve()

    for item in media_items:

        evidence = {
            "latitude": None,
            "longitude": None,
            "location_source": "unknown",
            "image_hash": None
        }

        evidence_by_id[item.id] = evidence

        if item.media_type != "image":
            continue

        if not item.local_path:
            continue

        path = Path(item.local_path).resolve()

        if not path.is_relative_to(media_root):
            continue

        if not path.is_file():
            continue

        try:

            evidence.update(
                extract_gps(path)
            )

            evidence["image_hash"] = (
                generate_image_hash(path)
            )

        except (OSError, ValueError, TypeError):

            logger.warning(
                "Image evidence extraction failed"
            )

    return evidence_by_id
