"""محرك Python + FastAPI داخلي يستقبل رسائل جسر واتساب على 127.0.0.1 فقط."""
from __future__ import annotations
import asyncio
import logging
import shutil
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Header, HTTPException, Request

from admin import AdminService
from config import config
from database import Database
from downloader import Downloader
from messages import Context, MessageHandler
from queue_manager import QueueManager
from whatsapp import WhatsAppClient

config.ensure_dirs()
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s",
                    handlers=[logging.FileHandler(config.logs_dir / "bot.log", encoding="utf-8"),
                              logging.StreamHandler()])
log = logging.getLogger("app")

db = Database(config.database_path)
max_mb = int(db.get_setting("max_file_mb", str(config.max_file_mb)) or config.max_file_mb)
downloader = Downloader(config.downloads_dir, max_mb)
whatsapp = WhatsAppClient(config.bridge_url, config.internal_token)
queue = QueueManager(config.max_concurrent, config.queue_max)
admin = AdminService(db, config, downloader, whatsapp)
handler = MessageHandler(Context(db, config, downloader, whatsapp, queue, admin))

async def cleanup_loop() -> None:
    while True:
        cutoff = time.time() - 6 * 3600
        for root in (config.downloads_dir, config.temp_dir):
            for child in root.iterdir() if root.exists() else []:
                try:
                    if child.stat().st_mtime < cutoff:
                        shutil.rmtree(child, ignore_errors=True) if child.is_dir() else child.unlink(missing_ok=True)
                except OSError:
                    pass
        await asyncio.sleep(3600)

@asynccontextmanager
async def lifespan(_app: FastAPI):
    await queue.start()
    task = asyncio.create_task(cleanup_loop())
    log.info("بدأ محرك البوت")
    yield
    task.cancel()
    await queue.stop()

app = FastAPI(title="WhatsApp Media Downloader (internal)", lifespan=lifespan)

def _auth(token: str | None) -> None:
    if token != config.internal_token:
        raise HTTPException(status_code=401, detail="unauthorized")

@app.get("/health")
async def health():
    return {"ok": True, "queue": queue.pending, "accepting": db.get_setting("accepting", "1") == "1"}

@app.post("/incoming")
async def incoming(request: Request, x_internal_token: str | None = Header(default=None)):
    _auth(x_internal_token)
    data = await request.json()
    chat_id, body = str(data.get("chatId", "")), str(data.get("body", ""))
    if not chat_id:
        raise HTTPException(status_code=400, detail="chatId required")
    async def _run():
        try:
            log.info("معالجة رسالة طولها %s تبدأ بـ %s", len(body), body[:20]); await handler.handle(chat_id, body); log.info("انتهت معالجة الرسالة")
        except Exception:
            log.exception("خطأ معالجة رسالة")
    asyncio.create_task(_run())
    return {"ok": True}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=config.api_host, port=config.api_port)
