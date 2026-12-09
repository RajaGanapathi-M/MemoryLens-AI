
from app.services.hosted_ai import AIProviderError
from app.services.fallback_manager import run_with_fallback


def primary_model():
    print("Checking Qwen primary model...")
    raise AIProviderError("Daily GPU quota exceeded")


def secondary_model():
    print("Switching to secondary model...")
    return "Mock backup response successful"


def emergency_model():
    print("Using emergency fallback...")
    return "Mock OCR and EXIF response"


result = run_with_fallback(
    primary=primary_model,
    secondary=secondary_model,
    emergency=emergency_model
)

print("\nFinal Result:")
print(result)
