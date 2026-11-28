"""Offline checks. All catalog writes go to a temporary directory."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from PIL import Image

from grainroom.catalog import library
from grainroom.catalog.search import SearchEngine
from grainroom.editing import editor, instructions
from grainroom.editing.presets import PRESET_EDITS


class CatalogTests(TestCase):
    def test_restore_then_edit_keeps_both_branches(self):
        with TemporaryDirectory() as directory:
            base = Path(directory)
            folders = {
                "ORIGINALS_DIR": base / "originals",
                "VERSIONS_DIR": base / "versions",
                "THUMBNAILS_DIR": base / "thumbs",
            }
            for folder in folders.values():
                folder.mkdir()
            with patch.multiple(library, BASE_DIR=base, **folders):
                catalog = library.StorageManager(base / "index.json")
                frame = Image.new("RGB", (640, 320), "red")
                original = catalog.add_original_image(frame, "red.png")
                key = original["id"]
                start = original["current_version_id"]
                catalog.add_version(key, frame, "First", "preset")
                catalog.revert_to_version(key, start)
                catalog.add_version(key, frame, "Second", "custom_prompt")
                saved = catalog.get_image(key)
                self.assertEqual(len(saved["versions"]), 3)
                self.assertEqual(catalog.get_active_version(saved)["parent_version_id"], start)
                for version in saved["versions"]:
                    self.assertTrue(catalog.get_version_image_path(version).exists())
                    with Image.open(base / version["thumbnail_path"]) as preview:
                        self.assertEqual(preview.size, (320, 160))
                self.assertTrue(catalog.delete_image(key))
                self.assertEqual(catalog.get_all_images(), [])
                for folder in folders.values():
                    self.assertEqual(list(folder.iterdir()), [])

    def test_search_ranks_synonyms_and_respects_limit(self):
        photos = [{"title": "Coffee cup"}, {"title": "Golden retriever"}]
        result = SearchEngine().search("show me photos of puppies", photos, top_k=1)
        self.assertEqual([item[0] for item in result], [photos[1]])


class EditorTests(TestCase):
    def setUp(self):
        self.frame = Image.new("RGB", (96, 64), "tan")
        self.engine = editor.EditEngine()

    def test_local_presets_keep_dimensions(self):
        for key in PRESET_EDITS:
            with self.subTest(preset=key):
                result, prompt, _ = self.engine.apply_preset(self.frame, key)
                self.assertEqual(result.size, self.frame.size)
                self.assertTrue(prompt)

    @patch.object(editor, "generate_with_openai_dalle", side_effect=TimeoutError)
    def test_failed_render_uses_same_local_filter(self, generate):
        expected, *_ = self.engine.apply_preset(self.frame, "golden_hour")
        result, *_ = self.engine.apply_preset(self.frame, "golden_hour", "openai", "test")
        generate.assert_called_once()
        self.assertEqual(result.tobytes(), expected.tobytes())

    @patch.object(editor, "generate_with_openai_dalle")
    @patch.object(editor, "synthesize_prompt_with_llm")
    def test_custom_edit_sends_prepared_prompt(self, synthesize, generate):
        synthesize.return_value = {"engineered_prompt": "Warm the sky"}
        generate.return_value = self.frame
        result = self.engine.apply_custom_instruction(
            self.frame, "sunset", engine_mode="openai", openai_key="test"
        )
        generate.assert_called_once_with("Warm the sky", api_key="test")
        self.assertIs(result["edited_image"], self.frame)

    @patch("requests.post")
    def test_prompt_uses_gemini_when_openai_is_unavailable(self, post):
        from unittest.mock import Mock

        response = Mock(status_code=200)
        response.json.return_value = {
            "candidates": [
                {"content": {"parts": [{"text": '{"engineered_prompt":"Evening light"}'}]}}
            ]
        }
        post.side_effect = [Mock(status_code=503), response]
        result = instructions.synthesize_prompt_with_llm(
            "sunset", "Coast", openai_key="test", gemini_key="test"
        )
        self.assertEqual(result["engineered_prompt"], "Evening light")
        self.assertIn("generativelanguage.googleapis.com", post.call_args.args[0])
