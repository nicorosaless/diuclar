"""The Aina Hack 2026 platform: one OpenAI-compatible API for the organisers' models (docs/aina-api.md).

The credentials are hardcoded on purpose so anyone with the (private) repo can use them; aina.env has the same
values for the shell. The key expires on 14/12/2026. Limits: 60 requests per minute and 20 at a time per team.

    from gencat.aina_api import client
    r = client().chat.completions.create(model="alia-40b", messages=[...])

    uv run python -m gencat.aina_api          # checks the key and lists the models
"""
import json
import os
import urllib.request

BASE_URL = os.environ.get("AINA_API_BASE", "https://hackathon-api.applied-intelligence.bsc.es/v1")
API_KEY = os.environ.get("AINA_API_KEY", "***REMOVED***")

CHAT_URL = "https://hackathon.applied-intelligence.bsc.es/"
CHAT_USER = "***REMOVED***"
CHAT_PASSWORD = "***REMOVED***"


def client(timeout=180, max_retries=3):
    """An OpenAI SDK client for the platform (needs the `openai` package, which the voz extra brings)."""
    from openai import OpenAI
    return OpenAI(base_url=BASE_URL, api_key=API_KEY, timeout=timeout, max_retries=max_retries)


def models():
    """Model ids the key can use, without the SDK."""
    request = urllib.request.Request(f"{BASE_URL}/models", headers={"Authorization": f"Bearer {API_KEY}"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return sorted(m["id"] for m in json.load(response)["data"])


if __name__ == "__main__":
    print(BASE_URL)
    for model in models():
        print(" ", model)
