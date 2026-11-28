import os
from pathlib import Path

from dotenv import load_dotenv

# Load environment variables if .env exists
load_dotenv()

# Base directories
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
IMAGES_DIR = DATA_DIR / "images"
ORIGINALS_DIR = IMAGES_DIR / "originals"
VERSIONS_DIR = IMAGES_DIR / "versions"
THUMBNAILS_DIR = IMAGES_DIR / "thumbnails"
METADATA_FILE = DATA_DIR / "metadata.json"
SAMPLES_DIR = BASE_DIR / "assets" / "samples"

# Ensure all directories exist
for p in [DATA_DIR, IMAGES_DIR, ORIGINALS_DIR, VERSIONS_DIR, THUMBNAILS_DIR, SAMPLES_DIR]:
    p.mkdir(parents=True, exist_ok=True)

# API Keys & Custom Endpoints
AZURE_OPENAI_API_KEY = os.getenv("AZURE_OPENAI_API_KEY", "").strip()
AZURE_OPENAI_ENDPOINT = os.getenv("AZURE_OPENAI_ENDPOINT", "").strip().rstrip("/")
if AZURE_OPENAI_ENDPOINT.endswith("/responses"):
    AZURE_OPENAI_ENDPOINT = AZURE_OPENAI_ENDPOINT[: -len("/responses")]

OPENAI_API_BASE = os.getenv("OPENAI_API_BASE", AZURE_OPENAI_ENDPOINT).strip().rstrip("/")
if OPENAI_API_BASE.endswith("/responses"):
    OPENAI_API_BASE = OPENAI_API_BASE[: -len("/responses")]

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip() or AZURE_OPENAI_API_KEY
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip() or os.getenv("GOOGLE_API_KEY", "").strip()

# AI Models Configuration
AZURE_OPENAI_MODEL = os.getenv("AZURE_OPENAI_MODEL", "gpt-4.1-mini").strip()
OPENAI_VISION_MODEL = os.getenv("OPENAI_VISION_MODEL", AZURE_OPENAI_MODEL).strip()
OPENAI_FAST_VISION_MODEL = os.getenv("OPENAI_FAST_VISION_MODEL", AZURE_OPENAI_MODEL).strip()
OPENAI_IMAGE_MODEL = os.getenv("OPENAI_IMAGE_MODEL", "dall-e-3").strip()
OPENAI_EMBEDDING_MODEL = "text-embedding-3-small"

GEMINI_VISION_MODEL = os.getenv("GEMINI_VISION_MODEL", "gemini-flash-latest").strip()
GEMINI_PRO_MODEL = "gemini-flash-latest"
GEMINI_IMAGEN_MODEL = "imagen-3.0-generate-002"
