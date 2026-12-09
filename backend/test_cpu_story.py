
import time

from app.services.hosted_ai import generate_cpu_story

prompt = """
Generate a short memory story in English and Tamil.

Available evidence:
- Three photographs
- A garden with green trees
- A blue sky
- Flowers beside a walking path
- Capture date: Unknown
- Location: Unknown

Rules:
- Use only the supplied evidence.
- Do not invent dates or locations.
- Write complete English and Tamil sections.
"""

start = time.perf_counter()

try:

    print("Testing CPU story model...")

    result = generate_cpu_story(prompt)

    print("\nGENERATED STORY:")
    print(result)

    has_tamil = any(
        "\u0b80" <= char <= "\u0bff"
        for char in result
    )

    print("\nTamil text present:", has_tamil)

    print(
        "Processing time:",
        round(time.perf_counter() - start, 2),
        "seconds"
    )

    assert result.strip(), "Empty response"
    assert has_tamil, "Tamil response missing"

    print("\nCPU STORY TEST PASSED")

except Exception as exc:

    print("\nCPU STORY TEST FAILED")
    print(type(exc).__name__, str(exc))
    raise
