
import httpx

from app.services.hosted_ai import (
    AIProviderError,
    check_api_response
)

status_codes = [200, 401, 402, 403, 404, 429, 503]

for status in status_codes:

    response = httpx.Response(status)

    try:
        check_api_response(response)
        print(f"{status}: Connection successful")

    except AIProviderError as exc:
        print(str(exc))

print("\nAPI error handling test completed.")
