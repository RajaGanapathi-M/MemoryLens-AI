
import inspect

from app.main import app
from app.main import process_album
from app.main import generate_album_story
from app.core.config import settings

print("Checking MemoryLens integration...\n")

checks = {
    "Vision integration":
        "analyze_image(" in inspect.getsource(process_album),

    "Story integration":
        "generate_hosted_story(" in inspect.getsource(
            generate_album_story
        ),

    "Vision error handling":
        "except AIProviderError" in inspect.getsource(
            process_album
        ),

    "Story error handling":
        "except AIProviderError" in inspect.getsource(
            generate_album_story
        ),

    "PostgreSQL configured":
        settings.database_url.startswith("postgresql"),

    "Story model configured":
        settings.story_model == settings.hf_vision_model
}

for name, status in checks.items():
    print(f"{name}: {'PASS' if status else 'FAIL'}")

print("\nRegistered API endpoints:")

for route in app.routes:
    if "process" in route.path or "story" in route.path:
        print(route.methods, route.path)

print("\nIntegration check completed.")
