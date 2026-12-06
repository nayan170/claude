import os, secrets, pathlib
ROOT = pathlib.Path(os.environ.get("NAYAN_HOME", pathlib.Path(__file__).resolve().parents[2]))
STORAGE = ROOT / "storage"
STORAGE.mkdir(parents=True, exist_ok=True)
DB_URL = os.environ.get("NAYAN_DB", f"sqlite:///{STORAGE / 'nayan.db'}")
_tok = STORAGE / ".api_token"
if not _tok.exists():
    _tok.write_text(secrets.token_urlsafe(32))
API_TOKEN = os.environ.get("NAYAN_TOKEN") or _tok.read_text().strip()
OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434")
COMFY_URL = os.environ.get("COMFYUI_URL", "http://127.0.0.1:8188")
MAX_RETRIES = 3
