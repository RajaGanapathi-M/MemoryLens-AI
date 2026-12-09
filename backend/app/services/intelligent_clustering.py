
import math

from PIL import Image, ImageOps

from app.services.event_clustering import (
    cluster_media_events,
    get_capture_timestamp
)


MAX_GPS_DISTANCE_KM = 10
MIN_GPS_CHANGE_KM = 1
MIN_TIME_GAP_HOURS = 3
VISUAL_SIMILARITY_THRESHOLD = 0.40


# GPS DISTANCE - HAVERSINE FORMULA

def gps_distance_km(lat1, lon1, lat2, lon2):

    radius = 6371.0

    lat1 = math.radians(lat1)
    lat2 = math.radians(lat2)

    delta_lat = lat2 - lat1
    delta_lon = math.radians(lon2 - lon1)

    a = (
        math.sin(delta_lat / 2) ** 2
        + math.cos(lat1)
        * math.cos(lat2)
        * math.sin(delta_lon / 2) ** 2
    )

    a = max(0.0, min(1.0, a))

    return 2 * radius * math.asin(math.sqrt(a))


# VISUAL FEATURE EXTRACTION

def generate_image_hash(image_path):

    with Image.open(image_path) as image:

        image = ImageOps.exif_transpose(image)

        image = image.convert("L").resize(
            (9, 8),
            Image.Resampling.LANCZOS
        )

        pixels = list(image.getdata())

        image_hash = 0

        for row in range(8):

            for col in range(8):

                left = pixels[row * 9 + col]
                right = pixels[row * 9 + col + 1]

                image_hash = (
                    image_hash << 1
                ) | int(left > right)

        return image_hash


def visual_similarity(hash1, hash2):

    if hash1 is None or hash2 is None:
        return None

    different_bits = (hash1 ^ hash2).bit_count()

    return 1.0 - different_bits / 64


# VALIDATE GPS EVIDENCE

def get_gps(evidence):

    if evidence.get("location_source") not in (
        "exif_gps",
        "user_confirmed"
    ):
        return None

    try:

        lat = float(evidence["latitude"])
        lon = float(evidence["longitude"])

        if (
            math.isfinite(lat)
            and math.isfinite(lon)
            and -90 <= lat <= 90
            and -180 <= lon <= 180
        ):
            return lat, lon

    except (KeyError, TypeError, ValueError):
        pass

    return None


# INTELLIGENT EVENT CLUSTERING

def cluster_intelligent(
    media_items,
    evidence_by_id=None
):

    evidence_by_id = evidence_by_id or {}

    time_clusters = cluster_media_events(
        media_items
    )

    final_clusters = []

    for cluster in time_clusters:

        current_cluster = []
        previous_item = None
        anchor_gps = None

        for item in cluster:

            evidence = evidence_by_id.get(
                item.id, {}
            )

            current_gps = get_gps(evidence)

            split_event = False

            if previous_item is not None:

                previous_evidence = (
                    evidence_by_id.get(
                        previous_item.id, {}
                    )
                )

                previous_time = (
                    get_capture_timestamp(
                        previous_item
                    )
                )

                current_time = (
                    get_capture_timestamp(item)
                )

                gap_hours = 0

                if previous_time and current_time:

                    gap_hours = (
                        current_time - previous_time
                    ).total_seconds() / 3600

                distance = None

                if anchor_gps and current_gps:

                    distance = gps_distance_km(
                        *anchor_gps,
                        *current_gps
                    )

                similarity = visual_similarity(
                    previous_evidence.get("image_hash"),
                    evidence.get("image_hash")
                )

                if (
                    distance is not None
                    and distance > MAX_GPS_DISTANCE_KM
                ):

                    split_event = True

                elif (
                    distance is not None
                    and distance > MIN_GPS_CHANGE_KM
                    and gap_hours >= MIN_TIME_GAP_HOURS
                    and similarity is not None
                    and similarity
                    < VISUAL_SIMILARITY_THRESHOLD
                ):

                    split_event = True

            if split_event and current_cluster:

                final_clusters.append(
                    current_cluster
                )

                current_cluster = []
                anchor_gps = None

            if anchor_gps is None and current_gps:
                anchor_gps = current_gps

            current_cluster.append(item)
            previous_item = item

        if current_cluster:

            final_clusters.append(
                current_cluster
            )

    return final_clusters
