
from gradio_client import Client
from app.core.config import settings

SPACE_ID = "RajaGanapathi-M/memorylens-ai-engine"

if not settings.hf_token:
    raise RuntimeError("HF_TOKEN is missing")

from gradio_client import Client
from app.core.config import settings

SPACE_ID = "RajaGanapathi-M/memorylens-ai-engine"

if not settings.hf_token:
    raise RuntimeError("HF_TOKEN is missing")

client = Client(
    SPACE_ID,
    token=settings.hf_token
)

print("\nSpace connected successfully!")
print("Model: Qwen3.8-27B")
print("Available API endpoints:\n")

client.view_api()

client = Client(
    SPACE_ID,
    token=settings.hf_token
)

print("\nSpace connected successfully!\n")

client.view_api()
