import base64
import json
import os
import re
from io import BytesIO
from typing import Any, Dict, Optional

import requests
from PIL import Image, ImageOps

from grainroom.editing.templates import (
    VISION_ANALYSIS_SYSTEM_PROMPT,
    VISION_ANALYSIS_USER_PROMPT,
)
from grainroom.settings import (
    GEMINI_API_KEY,
    GEMINI_VISION_MODEL,
    OPENAI_API_BASE,
    OPENAI_API_KEY,
    OPENAI_VISION_MODEL,
)


def _image_to_base64_jpeg(pil_image: Image.Image, max_dim: int = 1024) -> str:
    """Resize image if needed and encode as JPEG base64."""
    img = ImageOps.exif_transpose(pil_image).convert("RGB")
    w, h = img.size
    if max(w, h) > max_dim:
        scale = max_dim / float(max(w, h))
        img = img.resize((int(w * scale), int(h * scale)), Image.Resampling.LANCZOS)

    buffer = BytesIO()
    img.save(buffer, format="JPEG", quality=85)
    return base64.b64encode(buffer.getvalue()).decode("utf-8")


def _clean_json_response(text: str) -> Dict[str, Any]:
    """Extract and parse JSON object from LLM response text."""
    text = text.strip()
    # Strip markdown code fences if present
    match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if match:
        text = match.group(1)
    else:
        # Try to find first { and last }
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end != -1:
            text = text[start : end + 1]
    return json.loads(text)


def analyze_with_openai(
    image: Image.Image,
    api_key: Optional[str] = None,
    model: str = OPENAI_VISION_MODEL,
    base_url: Optional[str] = None,
) -> Dict[str, Any]:
    """Call OpenAI / Azure OpenAI GPT-4.1-mini Vision API to analyze image."""
    key = api_key or os.getenv("OPENAI_API_KEY") or OPENAI_API_KEY
    if not key:
        raise ValueError("OpenAI / Azure API Key is required for Vision analysis.")

    b64_img = _image_to_base64_jpeg(image)

    eff_base = (
        base_url or os.getenv("OPENAI_API_BASE") or OPENAI_API_BASE or "https://api.openai.com/v1"
    ).rstrip("/")
    if eff_base.endswith("/responses"):
        eff_base = eff_base[: -len("/responses")]

    endpoint_url = f"{eff_base}/chat/completions"

    headers = {"Content-Type": "application/json", "Authorization": f"Bearer {key}", "api-key": key}

    payload = {
        "model": model,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": VISION_ANALYSIS_SYSTEM_PROMPT},
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": VISION_ANALYSIS_USER_PROMPT},
                    {
                        "type": "image_url",
                        "image_url": {"url": f"data:image/jpeg;base64,{b64_img}", "detail": "high"},
                    },
                ],
            },
        ],
        "max_tokens": 800,
        "temperature": 0.2,
    }

    resp = requests.post(endpoint_url, headers=headers, json=payload, timeout=45)
    resp.raise_for_status()
    data = resp.json()
    content = data["choices"][0]["message"]["content"]
    return _clean_json_response(content)


def analyze_with_gemini(
    image: Image.Image, api_key: Optional[str] = None, model: str = GEMINI_VISION_MODEL
) -> Dict[str, Any]:
    """Call Google Gemini REST API with image inline data."""
    key = api_key or os.getenv("GEMINI_API_KEY") or GEMINI_API_KEY
    if not key:
        raise ValueError("Gemini API Key is required for Gemini Vision analysis.")

    b64_img = _image_to_base64_jpeg(image)

    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
    )
    headers = {"Content-Type": "application/json"}

    prompt_combined = (
        f"{VISION_ANALYSIS_SYSTEM_PROMPT}\n\n{VISION_ANALYSIS_USER_PROMPT}\nRespond with JSON only."
    )

    payload = {
        "contents": [
            {
                "parts": [
                    {"text": prompt_combined},
                    {"inline_data": {"mime_type": "image/jpeg", "data": b64_img}},
                ]
            }
        ],
        "generationConfig": {
            "response_mime_type": "application/json",
            "temperature": 0.2,
            "maxOutputTokens": 800,
        },
    }

    resp = requests.post(url, headers=headers, json=payload, timeout=45)
    resp.raise_for_status()
    data = resp.json()
    candidates = data.get("candidates", [])
    if not candidates:
        raise RuntimeError("No candidate response returned from Gemini.")
    text = candidates[0]["content"]["parts"][0]["text"]
    return _clean_json_response(text)
