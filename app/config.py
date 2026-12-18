import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _load_env():
    f = ROOT / ".env"
    if f.exists():
        for line in f.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())


_load_env()
DATA_DIR = Path(os.environ.get("DATA_DIR", "data"))
if not DATA_DIR.is_absolute():
    DATA_DIR = ROOT / DATA_DIR
PORT = int(os.environ.get("PORT", "8000"))
DOCKER_IMAGE = os.environ.get("DOCKER_IMAGE", "gosom/google-maps-scraper")
RUNS_DIR = DATA_DIR / "runs"
DB_PATH = DATA_DIR / "probe.db"
