from __future__ import annotations
import re
from urllib.parse import urlparse

URL_RE = re.compile(r"https?://[^\s]+", re.I)
PLATFORMS = {
    "youtube.com": "YouTube", "youtu.be": "YouTube", "m.youtube.com": "YouTube",
    "music.youtube.com": "YouTube", "youtube-nocookie.com": "YouTube",
    "tiktok.com": "TikTok", "vm.tiktok.com": "TikTok", "vt.tiktok.com": "TikTok",
    "instagram.com": "Instagram",
    "facebook.com": "Facebook", "fb.watch": "Facebook", "m.facebook.com": "Facebook",
}

def extract_url(text: str) -> str | None:
    m = URL_RE.search(text or "")
    return m.group(0).rstrip(").,،") if m else None

def detect_platform(url: str) -> str | None:
    host = (urlparse(url).hostname or "").lower().removeprefix("www.")
    if host in PLATFORMS:
        return PLATFORMS[host]
    for domain, name in PLATFORMS.items():
        if host.endswith("." + domain):
            return name
    return None

def normalize_phone(value: str) -> str:
    return re.sub(r"\D", "", value or "")

def chat_id_to_phone(chat_id: str) -> str:
    return normalize_phone((chat_id or "").split("@")[0])

def format_duration(seconds: int | float | None) -> str:
    if not seconds:
        return "غير معروف"
    s = int(seconds)
    h, rem = divmod(s, 3600)
    m, sec = divmod(rem, 60)
    return f"{h}:{m:02d}:{sec:02d}" if h else f"{m}:{sec:02d}"

def format_size(num_bytes: int | float | None) -> str:
    if not num_bytes:
        return "غير معروف"
    value = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024 or unit == "GB":
            return f"{value:.1f} {unit}"
        value /= 1024
    return f"{value:.1f} GB"
