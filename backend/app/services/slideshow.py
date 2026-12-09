import subprocess
from pathlib import Path
from sqlalchemy.orm import Session

from app.models import Album, Media


def generate_slideshow(db, album, output_path):

    import subprocess
    import tempfile
    import os

    from pathlib import Path
    from PIL import Image, ImageOps

    import imageio_ffmpeg

    from app.models import Media

    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()

    media = db.query(Media).filter(
        Media.album_id == album.id,
        Media.owner_id == album.owner_id,
        Media.media_type == "image"
    ).order_by(
        Media.original_timestamp.asc().nullslast(),
        Media.id
    ).limit(101).all()

    if not media:
        raise ValueError("Album contains no photos")

    if len(media) > 100:
        raise ValueError("Maximum 100 photos per export")

    root = Path("media").resolve()

    output = Path(output_path).resolve()
    output.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(
        prefix="slideshow_",
        dir=str(output.parent)
    ) as directory:

        folder = Path(directory)
        frames = []

        for index, item in enumerate(media):

            prepared = False

            for value in [
                item.local_path,
                item.thumbnail_key
            ]:

                if not value:
                    continue

                candidate = Path(value).resolve()

                if not candidate.is_relative_to(root):
                    continue

                if not candidate.is_file():
                    continue

                try:

                    with Image.open(candidate) as original:

                        image = ImageOps.exif_transpose(
                            original
                        ).convert("RGB")

                        image = ImageOps.contain(
                            image, (1280, 720)
                        )

                        canvas = Image.new(
                            "RGB",
                            (1280, 720),
                            (20, 30, 42)
                        )

                        canvas.paste(
                            image,
                            (
                                (1280-image.width)//2,
                                (720-image.height)//2
                            )
                        )

                        filename = f"frame_{index:04d}.jpg"

                        canvas.save(
                            folder / filename,
                            quality=92
                        )

                    frames.append(filename)
                    prepared = True
                    break

                except (OSError, ValueError):
                    continue

            if not prepared:
                raise ValueError(
                    "An album image is missing or unreadable"
                )

        # Each photo is displayed for 4 seconds.

        lines = []

        for frame in frames:

            lines.append(f"file '{frame}'")
            lines.append("duration 4")

        lines.append(f"file '{frames[-1]}'")

        (folder / "slides.txt").write_text(
            "\n".join(lines),
            encoding="utf-8"
        )

        result = subprocess.run(
            [
                ffmpeg,
                "-hide_banner",
                "-loglevel", "error",
                "-y",
                "-f", "concat",
                "-safe", "1",
                "-i", "slides.txt",
                "-vf", "fps=25",
                "-c:v", "libx264",
                "-preset", "fast",
                "-crf", "23",
                "-pix_fmt", "yuv420p",
                "-t", str(len(frames) * 4),
                "-movflags", "+faststart",
                "-an",
                "output.mp4"
            ],
            cwd=str(folder),
            capture_output=True,
            timeout=300
        )

        if result.returncode != 0:
            print("FFMPEG rendering failed", flush=True)
            raise RuntimeError("Video encoding failed")

        rendered = folder / "output.mp4"

        if not rendered.is_file() or not rendered.stat().st_size:
            raise RuntimeError("Video output is empty")

        os.replace(rendered, output)

    print("MP4 SLIDESHOW COMPLETED", flush=True)

    return str(output)
