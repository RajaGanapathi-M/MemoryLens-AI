
from datetime import datetime, timedelta, timezone


MAX_EVENT_GAP_HOURS = 6
MAX_EVENT_DURATION_HOURS = 24


def get_capture_timestamp(item):

    timestamp = getattr(
        item, "original_timestamp", None
    )

    if not isinstance(timestamp, datetime):
        return None

    if timestamp.tzinfo is not None:
        return timestamp.astimezone(timezone.utc)

    return timestamp


def cluster_media_events(media_items):

    naive_items = []
    aware_items = []
    undated_items = []

    for item in media_items:

        timestamp = get_capture_timestamp(item)

        if timestamp is None:
            undated_items.append(item)

        elif timestamp.tzinfo is None:
            naive_items.append((timestamp, item))

        else:
            aware_items.append((timestamp, item))

    clusters = []

    # Do not mix timestamps with unknown timezone
    # and timestamps with explicit timezone.

    for dated_items in (naive_items, aware_items):

        dated_items.sort(key=lambda pair: pair[0])

        current_cluster = []
        previous_time = None
        start_time = None

        for timestamp, item in dated_items:

            if not current_cluster:

                current_cluster = [item]
                start_time = timestamp
                previous_time = timestamp
                continue

            gap = timestamp - previous_time
            duration = timestamp - start_time

            if (
                gap > timedelta(
                    hours=MAX_EVENT_GAP_HOURS
                )
                or duration > timedelta(
                    hours=MAX_EVENT_DURATION_HOURS
                )
            ):

                clusters.append(current_cluster)

                current_cluster = [item]
                start_time = timestamp

            else:

                current_cluster.append(item)

            previous_time = timestamp

        if current_cluster:
            clusters.append(current_cluster)

    # Keep undated photos separate.
    # Never invent missing capture dates.

    for item in undated_items:
        clusters.append([item])

    return clusters
