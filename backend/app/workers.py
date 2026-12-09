from app.celery_app import celery_app


@celery_app.task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def process_album_task(self, album_id: str, owner_id: str):
    return {"album_id": album_id, "owner_id": owner_id, "status": "queued-for-api-worker"}
