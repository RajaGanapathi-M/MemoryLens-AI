from pathlib import Path
from uuid import uuid4

import boto3
from botocore.exceptions import BotoCoreError, ClientError
from fastapi import UploadFile

from app.core.config import settings


def configured_s3():
    if not settings.aws_s3_bucket or not settings.aws_access_key_id:
        return None
    return boto3.client(
        "s3",
        region_name=settings.aws_region,
        aws_access_key_id=settings.aws_access_key_id,
        aws_secret_access_key=settings.aws_secret_access_key,
    )


async def store_upload(owner_id: str, album_id: str, upload: UploadFile) -> tuple[str, str]:
    safe_name = Path(upload.filename or "upload").name
    key = f"users/{owner_id}/albums/{album_id}/{uuid4()}-{safe_name}"
    data = await upload.read()
    local_dir = Path("media") / owner_id / album_id
    local_dir.mkdir(parents=True, exist_ok=True)
    local_path = local_dir / f"{uuid4()}-{safe_name}"
    local_path.write_bytes(data)
    client = configured_s3()
    if client:
        try:
            client.put_object(Bucket=settings.aws_s3_bucket, Key=key, Body=data, ContentType=upload.content_type)
        except (BotoCoreError, ClientError) as exc:
            if settings.s3_required:
                raise RuntimeError(f"AWS S3 upload failed: {exc}")
    return key, str(local_path)

