
import httpx

from app.core.config import settings

model = settings.hf_vision_model

url = f"https://huggingface.co/api/models/{model}"

try:
    response = httpx.get(
        url,
        params={
            "expand": "inferenceProviderMapping"
        },
        timeout=30
    )

    response.raise_for_status()

    data = response.json()

    providers = data.get(
        "inferenceProviderMapping", {}
    )

    print("Model:", model)

    if providers:
        print("Available providers:")

        for provider, details in providers.items():
            print("\nProvider:", provider)
            print("Status:", details.get("status"))
            print("Task:", details.get("task"))

    else:
        print("No hosted inference provider available")

except Exception as exc:
    print("Model check failed:", str(exc))
