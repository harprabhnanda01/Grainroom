import base64
import os
from io import BytesIO
from typing import Optional

import requests
from PIL import Image

from grainroom.settings import (
    OPENAI_API_KEY,
)


def generate_with_openai_dalle(prompt: str, api_key: Optional[str] = None) -> Image.Image:
    """Generate or reimagine image via OpenAI DALL-E 3 API."""
    key = api_key or os.getenv("OPENAI_API_KEY") or OPENAI_API_KEY
    if not key:
        raise ValueError("OpenAI API key missing")

    headers = {"Content-Type": "application/json", "Authorization": f"Bearer {key}"}
    payload = {
        "model": "dall-e-3",
        "prompt": prompt[:1000],
        "n": 1,
        "size": "1024x1024",
        "response_format": "b64_json",
    }

    resp = requests.post(
        "https://api.openai.com/v1/images/generations", headers=headers, json=payload, timeout=90
    )
    resp.raise_for_status()
    b64_data = resp.json()["data"][0]["b64_json"]
    return Image.open(BytesIO(base64.b64decode(b64_data)))
