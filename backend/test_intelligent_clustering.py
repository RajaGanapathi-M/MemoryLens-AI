
import tempfile

from pathlib import Path
from datetime import datetime
from types import SimpleNamespace
from PIL import Image

from app.services.intelligent_clustering import (
    gps_distance_km,
    generate_image_hash,
    visual_similarity,
    cluster_intelligent
)


# TEST 1: GPS distance

distance = gps_distance_km(
    10.0, 78.0,
    11.0, 78.0
)

assert 110 < distance < 112

print("TEST 1: GPS distance - PASSED")


# TEST 2: Visual hashing

with tempfile.TemporaryDirectory() as folder:

    path = Path(folder) / "sample.png"

    Image.new(
        "RGB", (100, 100), "blue"
    ).save(path)

    hash1 = generate_image_hash(path)
    hash2 = generate_image_hash(path)

    assert visual_similarity(hash1, hash2) == 1.0

    assert visual_similarity(
        0, (1 << 64) - 1
    ) == 0.0

    print("TEST 2: Visual similarity - PASSED")


# TEST 3: Event clustering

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
            2026, 12, 5, 10, 0
        )
    ),
    SimpleNamespace(
        id="photo3",
        original_timestamp=datetime(
            2026, 12, 5, 11, 0
        )
    )
]


# Synthetic GPS evidence

evidence = {
    "photo1": {
        "latitude": 10.0,
        "longitude": 78.0,
        "location_source": "exif_gps",
        "image_hash": 0
    },
    "photo2": {
        "latitude": 10.001,
        "longitude": 78.001,
        "location_source": "exif_gps",
        "image_hash": 0
    },
    "photo3": {
        "latitude": 11.0,
        "longitude": 78.0,
        "location_source": "exif_gps",
        "image_hash": (1 << 64) - 1
    }
}


clusters = cluster_intelligent(
    media,
    evidence
)

assert len(clusters) == 2
assert len(clusters[0]) == 2
assert len(clusters[1]) == 1

for index, cluster in enumerate(
    clusters, start=1
):
    print(
        f"Event {index}:",
        [item.id for item in cluster]
    )

print("TEST 3: GPS event clustering - PASSED")


# TEST 4: Missing evidence

assert len(cluster_intelligent(media)) == 1

print("TEST 4: Missing GPS handling - PASSED")

print("\nALL INTELLIGENT CLUSTERING TESTS PASSED")

