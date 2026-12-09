
from datetime import datetime
from types import SimpleNamespace

from app.services.event_clustering import (
    cluster_media_events
)


media = [
    SimpleNamespace(
        id="photo1",
        original_timestamp=datetime(
            2026, 12, 5, 9, 0
        )
    ),
    SimpleNamespace(
        id="photo2",
        original_timestamp=datetime(
            2026, 12, 5, 10, 30
        )
    ),
    SimpleNamespace(
        id="photo3",
        original_timestamp=datetime(
            2026, 12, 5, 11, 45
        )
    ),
    SimpleNamespace(
        id="photo4",
        original_timestamp=datetime(
            2026, 12, 6, 8, 0
        )
    ),
    SimpleNamespace(
        id="photo5",
        original_timestamp=datetime(
            2026, 12, 6, 9, 15
        )
    ),
    SimpleNamespace(
        id="photo6",
        original_timestamp=None
    )
]

clusters = cluster_media_events(media)

print("Total media:", len(media))
print("Total groups:", len(clusters))

for index, cluster in enumerate(
    clusters, start=1
):

    print(f"\nGroup {index}:")

    for item in cluster:
        print(
            item.id,
            item.original_timestamp
        )

assert len(clusters) == 3
assert len(clusters[0]) == 3
assert len(clusters[1]) == 2
assert len(clusters[2]) == 1

assert clusters[2][0].original_timestamp is None

assert cluster_media_events([]) == []

print("\nALL EVENT CLUSTERING TESTS PASSED")
