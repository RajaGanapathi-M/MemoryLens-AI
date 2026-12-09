
import logging

from app.services.hosted_ai import AIProviderError

logger = logging.getLogger(__name__)


def run_with_fallback(primary, secondary, emergency):

    providers = [
        ("primary", primary),
        ("secondary", secondary),
        ("emergency", emergency)
    ]

    for name, provider in providers:

        try:
            result = provider()

            logger.info("%s provider successful", name)

            return {
                "status": "success",
                "provider": name,
                "result": result
            }

        except AIProviderError:
            logger.warning("%s provider unavailable", name)

    raise AIProviderError("All AI providers unavailable")
