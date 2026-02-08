"""LLM API client - uses Mistral AI."""

import os
import requests


MISTRAL_API_URL = "https://api.mistral.ai/v1/chat/completions"


def generate_content(prompt: str) -> str:
    """Call Mistral API and return the text response."""
    api_key = os.getenv("MISTRAL_API_KEY")
    if not api_key:
        raise ValueError("MISTRAL_API_KEY not set in environment")

    response = requests.post(
        MISTRAL_API_URL,
        headers={
            "Authorization": "Bearer " + api_key,
            "Content-Type": "application/json"
        },
        json={
            "model": "mistral-small-latest",
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.3
        },
        timeout=60
    )

    if response.status_code != 200:
        raise RuntimeError(f"Mistral API error ({response.status_code}): {response.text}")

    data = response.json()
    try:
        return data["choices"][0]["message"]["content"]
    except (KeyError, IndexError):
        raise RuntimeError(f"Unexpected Mistral API response: {data}")
