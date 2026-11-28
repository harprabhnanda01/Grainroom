# Grainroom

A photo library and editor built with Streamlit. Find photos using descriptions, try a look, and return to any saved version.

## Start on Windows

Double-click **Launch Grainroom.cmd** with Python installed. The launcher installs missing dependencies in a virtual environment under %LOCALAPPDATA%\Grainroom. The first setup may require internet access. Keep the terminal open while using the app.

For manual setup, run these commands from the project directory in a Python virtual environment.

```sh
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

## Try a photo

1. In **Collection**, search for “warm light” or use **Import** to add a PNG, JPEG or WebP. **Details** shows the caption, tags and any search matches.
2. Choose **Edit**. Apply a preset or describe a change. Compare the result with the original and download the active JPEG.
3. In **History**, pick an earlier version and choose **Restore**. Later versions remain available.
4. Use **Prompt lab** to preview how a scene description changes an editing instruction without saving a photo.

## Processing

Without keys, Grainroom uses local image filters, metadata search and rule-based descriptions. Local filters approximate edits and cannot generate arbitrary objects. For cloud processing, use **API connections** in the sidebar or copy `.env.example` to `.env` and fill in the relevant settings. Select the desired engine after entering credentials. OpenAI, Azure OpenAI and Google Gemini support depends on model access and endpoint configuration.

With credentials configured, prompt generation may use cloud services even when local filters are selected. Leave keys unset for offline use.

## Library and source files

Keep `data/metadata.json` and `data/images/` together when backing up. The gallery crops previews to fit. The editor shows the full frame.

**Reset library** replaces every photo and version with four examples from `assets/samples/`. Running `python seed_sample_data.py` does the same immediately, without a confirmation dialog.

The interface lives in `app.py`, `assets/style.css` and `.streamlit/config.toml`. 
- `grainroom/catalog/` stores photos and versions, builds captions and ranks search results.
- `grainroom/editing/` defines presets, local filters and the prompt and rendering workflow.
- `grainroom/providers/` contains vision, image generation and embedding clients.
- `grainroom/settings.py` reads environment variables and resolves project paths.

Run `python -m unittest discover -v` from the project root for offline checks.

 See the [API and prompt guide](docs/API_AND_PROMPTS.md) and [prompt notebook](notebooks/prompt_engineering.ipynb).
