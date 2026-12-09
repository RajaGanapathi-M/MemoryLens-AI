& .\.venv\Scripts\Activate.ps1
Set-Location backend
celery -A app.celery_app.celery_app worker --loglevel=info
