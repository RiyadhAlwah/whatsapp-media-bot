from __future__ import annotations
import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent

def _load_dotenv() -> None:
    env = ROOT / ".env"
    if not env.exists():
        return
    for line in env.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))

_load_dotenv()

def _int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except ValueError:
        return default

@dataclass(frozen=True)
class Config:
    admin_phone: str = os.getenv("ADMIN_PHONE", "").replace("+", "").replace(" ", "")
    whatsapp_phone: str = os.getenv("WHATSAPP_PHONE", "").replace("+", "").replace(" ", "")
    max_file_mb: int = _int("MAX_FILE_MB", 64)
    daily_limit: int = _int("DAILY_LIMIT", 20)
    rate_limit_seconds: int = _int("RATE_LIMIT_SECONDS", 20)
    max_concurrent: int = _int("MAX_CONCURRENT_DOWNLOADS", 2)
    queue_max: int = _int("QUEUE_MAX", 50)
    api_host: str = os.getenv("API_HOST", "127.0.0.1")
    api_port: int = _int("API_PORT", 8000)
    bridge_url: str = os.getenv("BRIDGE_URL", "http://127.0.0.1:3001")
    internal_token: str = os.getenv("INTERNAL_TOKEN", "change-me-local-token")
    data_dir: Path = Path(os.getenv("DATA_DIR", str(ROOT)))
    database_path: Path = Path(os.getenv("DATABASE_PATH", str(Path(os.getenv("DATA_DIR", str(ROOT))) / "database" / "bot.db")))
    downloads_dir: Path = ROOT / "downloads"
    temp_dir: Path = ROOT / "temp"
    logs_dir: Path = ROOT / "logs"
    sessions_dir: Path = Path(os.getenv("DATA_DIR", str(ROOT))) / "sessions"

    def ensure_dirs(self) -> None:
        for p in (self.downloads_dir, self.temp_dir, self.logs_dir, self.sessions_dir, self.database_path.parent):
            p.mkdir(parents=True, exist_ok=True)

config = Config()
