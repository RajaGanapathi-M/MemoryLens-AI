from datetime import timedelta

import numpy as np
from sklearn.cluster import DBSCAN

from app.models import Media


def cluster_media(media: list[Media], eps: float = 0.55, min_samples: int = 1) -> list[list[Media]]:
    if not media:
        return []
    vectors = []
    for item in media:
        timestamp = item.original_timestamp or item.estimated_timestamp
        timestamp_score = timestamp.timestamp() / 86400 if timestamp else 0.0
        lat = item.latitude or 0.0
        lon = item.longitude or 0.0
        vectors.append([timestamp_score / 100000.0, lat / 180.0, lon / 360.0])
    matrix = np.asarray(vectors, dtype=float)
    labels = DBSCAN(eps=eps, min_samples=min_samples).fit_predict(matrix)
    clusters: dict[int, list[Media]] = {}
    for item, label in zip(media, labels):
        clusters.setdefault(int(label), []).append(item)
    return list(clusters.values())


def estimate_missing(media: list[Media]) -> None:
    dated = [item for item in media if item.original_timestamp]
    if not dated:
        return
    dated.sort(key=lambda item: item.original_timestamp)
    by_date = {item.original_timestamp.date(): item for item in dated}
    for item in media:
        if item.original_timestamp:
            continue
        closest = min(dated, key=lambda candidate: abs((candidate.original_timestamp - (item.original_timestamp or candidate.original_timestamp)).total_seconds()))
        item.estimated_timestamp = closest.original_timestamp
        item.timestamp_source = "neighbor_estimate"
        item.confidence = min(70, 50 + len(by_date) * 2)

