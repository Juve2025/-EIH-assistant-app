import os
from dotenv import load_dotenv

# Load .env file if present
load_dotenv()


def _normalize_manus_base_url(url):
    normalized = (url or "https://api.manus.ai").rstrip("/")
    if normalized.endswith("/v1") or normalized.endswith("/v2"):
        normalized = normalized.rsplit("/", 1)[0]
    return normalized

# Manus AI Configuration
# Set via .env or environment variable: MANUS_API_KEY="sk-..."
MANUS_API_KEY = os.getenv("MANUS_API_KEY", "YOUR_MANUS_API_KEY_HERE")
MANUS_BASE_URL = _normalize_manus_base_url(
    os.getenv("MANUS_BASE_URL", "https://api.manus.ai")
)
