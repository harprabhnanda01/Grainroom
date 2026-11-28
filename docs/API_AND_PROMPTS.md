# How Grainroom processes a photo

## Import and search

The catalog stores the original file, a JPEG thumbnail and a record in `data/metadata.json`. JPEG uploads are re-encoded after orientation correction. Each record has a stable image ID and a pointer to the selected version.

When captioning is enabled, the selected vision provider receives a JPEG scaled to at most 1024 pixels on its longest side. The local fallback uses image statistics and filename hints. Its descriptions can be generic or inaccurate.

Search runs locally. It compares the query with text from each photo and its edit history using TF-IDF and cosine similarity. Matches in titles, tags, object names and captions add weight. The percentages in the gallery are ranking scores. The embedding clients in `providers/embeddings.py` are available separately.

## From instruction to edit

For a request like “warm up the sunset”, the app combines the instruction with the saved caption and objects. The prompt builder in `editing/instructions.py` tries configured OpenAI credentials first, then Gemini, then a local template. This order applies even when the selected renderer is local. Leave credentials unset to keep processing offline.

The prompt preview includes the proposed change, a category, the prompt and details to avoid. The renderer uses the positive prompt for remote image generation. The local editor reads the original instruction and applies matching Pillow and NumPy filters.

| Operation | Implementation |
| --- | --- |
| OpenAI or Azure vision and prompt writing | Chat completions at the configured base URL |
| Gemini vision and prompt writing | Gemini generateContent endpoint |
| OpenAI image generation | Public OpenAI image generations endpoint with a text prompt and a 1024 × 1024 output request |
| Local and Gemini image editing | Local filters, also used if remote generation fails |

The remote generator receives text only. It may change the subject or composition. The custom Azure endpoint applies to chat requests. The image generator still uses the public OpenAI endpoint.

## Version history

Each edit saves a JPEG, a thumbnail and a reference to the active parent version. Restoring an earlier version moves the active pointer. For example, restoring v0 after creating v1 and then editing again creates v2 with v0 as its parent. Both edits remain available.

Run `python -m unittest discover -v` to check this behavior in a temporary library. The provider tests use simulated responses.
