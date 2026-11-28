from typing import Any, Dict, Optional, Tuple

from PIL import Image

from grainroom.editing.filters import (
    apply_natural_language_edit_local,
    apply_preset_filter,
)
from grainroom.editing.instructions import synthesize_prompt_with_llm
from grainroom.editing.presets import PRESET_EDITS
from grainroom.editing.templates import PRESET_PROMPT_ENGINEERED
from grainroom.providers.images import generate_with_openai_dalle


def _render(prompt, engine_mode, openai_key, local_render, local_label):
    """Only OpenAI renders remotely. Defer local work until it is needed."""
    if engine_mode == "openai" and openai_key:
        try:
            return generate_with_openai_dalle(prompt, api_key=openai_key), "OpenAI DALL-E 3"
        except Exception as exc:
            print(f"Image generation failed ({type(exc).__name__}). Applying local filters.")
    return local_render(), local_label


class EditEngine:
    """Render a preset or a free-form instruction against the current version."""

    def apply_preset(
        self,
        image: Image.Image,
        preset_key: str,
        engine_mode: str = "local",
        openai_key: Optional[str] = None,
        gemini_key: Optional[str] = None,
    ) -> Tuple[Image.Image, str, str]:
        """Apply a curated preset edit.

        Returns:
            (edited_image, engineered_prompt, model_used)
        """
        preset_info = PRESET_EDITS.get(preset_key, {})
        engineered_prompt = PRESET_PROMPT_ENGINEERED.get(
            preset_key, preset_info.get("prompt_template", "")
        )

        rendered, label = _render(
            engineered_prompt,
            engine_mode,
            openai_key,
            lambda: apply_preset_filter(image, preset_key),
            f"Smart Engine ({preset_info.get('label', preset_key)})",
        )
        return rendered, engineered_prompt, label

    def apply_custom_instruction(
        self,
        image: Image.Image,
        instruction: str,
        image_caption: str = "",
        objects_list: list = None,
        engine_mode: str = "local",
        openai_key: Optional[str] = None,
        gemini_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Process custom natural language edit instruction.

        Returns a dict containing:
            - edited_image: PIL Image
            - engineered_prompt: synthesized prompt
            - negative_prompt: negative constraints
            - edit_category: category classification
            - model_used: name of engine/model
            - summary: 1-sentence summary
        """
        # Step 1: Synthesize prompt
        synth = synthesize_prompt_with_llm(
            instruction, image_caption, objects_list, openai_key=openai_key, gemini_key=gemini_key
        )
        engineered_prompt = synth.get("engineered_prompt", instruction)

        rendered, label = _render(
            engineered_prompt,
            engine_mode,
            openai_key,
            lambda: apply_natural_language_edit_local(image, instruction),
            "Smart Neural Vision Engine (Local)",
        )
        default_negative = "" if label == "OpenAI DALL-E 3" else "blurry, low fidelity"
        return {
            "edited_image": rendered,
            "engineered_prompt": engineered_prompt,
            "negative_prompt": synth.get("negative_prompt", default_negative),
            "edit_category": synth.get("edit_category", "Custom Edit"),
            "model_used": label,
            "summary": synth.get("summary_of_changes", instruction),
        }
