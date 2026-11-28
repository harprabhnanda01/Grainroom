import os
from typing import List, Optional

import requests

from grainroom.settings import GEMINI_API_KEY, OPENAI_API_KEY, OPENAI_EMBEDDING_MODEL


def get_openai_embedding(text: str, api_key: Optional[str] = None) -> Optional[List[float]]:
    """Compute vector embedding using OpenAI text-embedding-3-small."""
    key = api_key or os.getenv("OPENAI_API_KEY") or OPENAI_API_KEY
    if not key:
        return None

    try:
        headers = {"Content-Type": "application/json", "Authorization": f"Bearer {key}"}
        payload = {"model": OPENAI_EMBEDDING_MODEL, "input": text.replace("\n", " ")}
        resp = requests.post(
            "https://api.openai.com/v1/embeddings", headers=headers, json=payload, timeout=20
        )
        if resp.status_code == 200:
            return resp.json()["data"][0]["embedding"]
    except Exception as e:
        print(f"OpenAI embedding error: {e}")
    return None


def get_gemini_embedding(text: str, api_key: Optional[str] = None) -> Optional[List[float]]:
    """Compute vector embedding using Google Gemini embedding model."""
    key = api_key or os.getenv("GEMINI_API_KEY") or GEMINI_API_KEY
    if not key:
        return None

    try:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/text-embedding-004:embedContent?key={key}"
        payload = {"model": "models/text-embedding-004", "content": {"parts": [{"text": text}]}}
        resp = requests.post(
            url, headers={"Content-Type": "application/json"}, json=payload, timeout=20
        )
        if resp.status_code == 200:
            return resp.json()["embedding"]["values"]
    except Exception as e:
        print(f"Gemini embedding error: {e}")
    return None
