import json
import os
from typing import Dict, Optional

import requests

from grainroom.editing.templates import (
    EDIT_PROMPT_SYNTHESIZER_SYSTEM,
    build_edit_synthesis_prompt,
)
from grainroom.settings import (
    GEMINI_API_KEY,
    GEMINI_VISION_MODEL,
    OPENAI_API_BASE,
    OPENAI_API_KEY,
    OPENAI_FAST_VISION_MODEL,
)


def synthesize_prompt_with_llm(
    user_instruction: str,
    image_caption: str,
    objects_list: list = None,
    openai_key: Optional[str] = None,
    gemini_key: Optional[str] = None,
) -> Dict[str, str]:
    """Expands casual user edit instructions into a prompt-engineered specification."""
    prompt_text = build_edit_synthesis_prompt(user_instruction, image_caption, objects_list)
    eff_openai_key = openai_key or os.getenv("OPENAI_API_KEY") or OPENAI_API_KEY
    eff_gemini_key = gemini_key or os.getenv("GEMINI_API_KEY") or GEMINI_API_KEY

    # 1. Try OpenAI / Azure OpenAI if key available
    if eff_openai_key:
        try:
            eff_base = (
                os.getenv("OPENAI_API_BASE") or OPENAI_API_BASE or "https://api.openai.com/v1"
            ).rstrip("/")
            if eff_base.endswith("/responses"):
                eff_base = eff_base[: -len("/responses")]

            endpoint_url = f"{eff_base}/chat/completions"
            model = os.getenv("AZURE_OPENAI_MODEL") or OPENAI_FAST_VISION_MODEL or "gpt-4.1-mini"

            headers = {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {eff_openai_key}",
                "api-key": eff_openai_key,
            }
            payload = {
                "model": model,
                "response_format": {"type": "json_object"},
                "messages": [
                    {"role": "system", "content": EDIT_PROMPT_SYNTHESIZER_SYSTEM},
                    {"role": "user", "content": prompt_text},
                ],
                "temperature": 0.4,
            }
            resp = requests.post(endpoint_url, headers=headers, json=payload, timeout=25)
            if resp.status_code == 200:
                data = resp.json()
                raw_json = data["choices"][0]["message"]["content"]
                return json.loads(raw_json)
        except Exception as e:
            print(f"Synthesizer OpenAI call failed, falling back: {e}")

    # 2. Try Gemini if key available
    if eff_gemini_key:
        try:
            gem_model = (
                os.getenv("GEMINI_VISION_MODEL") or GEMINI_VISION_MODEL or "gemini-flash-latest"
            )
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{gem_model}:generateContent?key={eff_gemini_key}"
            payload = {
                "contents": [
                    {
                        "parts": [
                            {
                                "text": f"{EDIT_PROMPT_SYNTHESIZER_SYSTEM}\n\n{prompt_text}\nReturn JSON only."
                            }
                        ]
                    }
                ],
                "generationConfig": {"response_mime_type": "application/json", "temperature": 0.4},
            }
            resp = requests.post(
                url, headers={"Content-Type": "application/json"}, json=payload, timeout=25
            )
            if resp.status_code == 200:
                data = resp.json()
                text = data["candidates"][0]["content"]["parts"][0]["text"]
                return json.loads(text)
        except Exception as e:
            print(f"Synthesizer Gemini call failed, falling back: {e}")

    # 3. Rule-based prompt synthesizer fallback
    inst_lower = user_instruction.lower()
    engineered = (
        f"Professional photograph modification. Original scene context: {image_caption}. "
        f"Apply the following edit seamlessly: {user_instruction}. "
        f"Preserve original core subject identity and natural perspective lighting with photographic 8k fidelity."
    )
    category = "General Edit"
    if "remove background" in inst_lower:
        category = "Background Removal"
    elif "add" in inst_lower:
        category = "Object Insertion"
    elif "remove" in inst_lower:
        category = "Object Removal"
    elif any(k in inst_lower for k in ["color", "sunset", "lighting", "golden", "mood"]):
        category = "Color/Lighting"

    return {
        "engineered_prompt": engineered,
        "negative_prompt": "blurry, low quality, artifacts, distorted proportions, duplicate subjects",
        "edit_category": category,
        "summary_of_changes": f"Applied edit request: {user_instruction}",
    }
