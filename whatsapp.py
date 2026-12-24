from __future__ import annotations
import asyncio
import json
import urllib.request
from pathlib import Path

class WhatsAppClient:
    """يتحدث مع جسر Node المحلي فقط (127.0.0.1)."""
    def __init__(self, bridge_url: str, token: str):
        self.base = bridge_url.rstrip("/")
        self.token = token

    def _post_sync(self, path: str, payload: dict) -> dict:
        req = urllib.request.Request(
            self.base + path, data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json", "X-Internal-Token": self.token}, method="POST")
        with urllib.request.urlopen(req, timeout=120) as resp:
            return json.loads(resp.read().decode() or "{}")

    async def send_text(self, chat_id: str, text: str) -> None:
        await asyncio.to_thread(self._post_sync, "/send", {"chatId": chat_id, "text": text})

    async def send_media(self, chat_id: str, path: Path, caption: str = "") -> None:
        await asyncio.to_thread(self._post_sync, "/send-media",
                                {"chatId": chat_id, "path": str(path.resolve()), "caption": caption})

    async def status(self) -> dict:
        def _get():
            req = urllib.request.Request(self.base + "/status", headers={"X-Internal-Token": self.token})
            with urllib.request.urlopen(req, timeout=10) as resp:
                return json.loads(resp.read().decode() or "{}")
        return await asyncio.to_thread(_get)
