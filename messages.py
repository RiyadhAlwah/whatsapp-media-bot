from __future__ import annotations
import shutil
import time
from dataclasses import dataclass

from admin import AdminService
from downloader import DownloadError
from downloads import process_download
from start import HELP, WELCOME
from utils import chat_id_to_phone, detect_platform, extract_url, format_duration, format_size

@dataclass
class Context:
    db: object
    config: object
    downloader: object
    whatsapp: object
    queue: object
    admin: AdminService

class MessageHandler:
    def __init__(self, ctx: Context):
        self.ctx = ctx
        self.pending_mp3: set[str] = set()
        self.last_request: dict[str, float] = {}

    async def handle(self, chat_id: str, body: str) -> None:
        ctx, wa = self.ctx, self.ctx.whatsapp
        phone = chat_id_to_phone(chat_id)
        text = (body or "").strip()
        user = ctx.db.touch_user(phone)
        if user["banned"]:
            await wa.send_text(chat_id, "⛔ أنت محظور من استخدام هذا البوت.")
            return
        low = text.lower()
        if low.startswith("/admin"):
            if not ctx.admin.is_admin(phone):
                await wa.send_text(chat_id, "هذا الأمر للمشرف فقط.")
                return
            await wa.send_text(chat_id, await ctx.admin.handle(chat_id, text))
            return
        if low in ("/start", "start", "ابدأ"):
            await wa.send_text(chat_id, WELCOME)
            return
        if low in ("/help", "help", "مساعدة"):
            await wa.send_text(chat_id, HELP)
            return
        if low == "/status":
            try:
                st = await wa.status()
                ready = "متصل ✅" if st.get("ready") else "غير متصل ⚠️"
            except Exception:
                ready = "الجسر غير متاح ⚠️"
            accepting = ctx.db.get_setting("accepting", "1") == "1"
            await wa.send_text(chat_id, f"حالة البوت: {ready}\nاستقبال الطلبات: {'يعمل' if accepting else 'متوقف'}\nفي الطابور: {ctx.queue.pending}")
            return

        audio_only = False
        if low.startswith("/mp3"):
            audio_only = True
            text = text[4:].strip()
            if not extract_url(text):
                self.pending_mp3.add(phone)
                await wa.send_text(chat_id, "🎵 أرسل الآن رابط الفيديو وسأستخرج الصوت MP3.")
                return
        elif phone in self.pending_mp3:
            audio_only = True
            self.pending_mp3.discard(phone)

        url = extract_url(text)
        if not url:
            await wa.send_text(chat_id, "أرسل رابط فيديو من YouTube أو TikTok أو Instagram أو Facebook، أو /help للمساعدة.")
            return
        if not detect_platform(url):
            await wa.send_text(chat_id, "⚠️ المنصة غير مدعومة. المنصات المدعومة: YouTube وTikTok وInstagram وFacebook.")
            return
        if ctx.db.get_setting("accepting", "1") != "1" and not ctx.admin.is_admin(phone):
            await wa.send_text(chat_id, "⏸️ استقبال طلبات التحميل متوقف مؤقتًا من المشرف.")
            return
        now = time.monotonic()
        if now - self.last_request.get(phone, 0) < ctx.config.rate_limit_seconds and not ctx.admin.is_admin(phone):
            await wa.send_text(chat_id, f"⏳ انتظر {ctx.config.rate_limit_seconds} ثانية بين كل طلب.")
            return
        if ctx.db.today_count(phone) >= ctx.config.daily_limit and not ctx.admin.is_admin(phone):
            await wa.send_text(chat_id, "⚠️ تجاوزت الحد اليومي للتحميلات، حاول غدًا.")
            return
        self.last_request[phone] = now
        ctx.db.mark_request(phone)

        async def job():
            await self._download(chat_id, phone, url, audio_only)
        if not ctx.queue.submit(phone, job):
            await wa.send_text(chat_id, "⏳ لديك طلب قيد المعالجة أو الطابور ممتلئ، انتظر قليلًا.")
        else:
            await wa.send_text(chat_id, "📥 تم استلام طلبك، جارٍ المعالجة...")

    async def _download(self, chat_id: str, phone: str, url: str, audio_only: bool) -> None:
        # process_download يرسل المعلومات والملف ويسجل النتيجة؛
        # هنا نضمن تنظيف مجلدات التحميل القديمة بعد كل عملية.
        await process_download(self.ctx, chat_id, phone, url, audio_only)
        self._cleanup_old()

    def _cleanup_old(self, max_age_hours: int = 6) -> None:
        import time as _time
        root = self.ctx.config.downloads_dir
        cutoff = _time.time() - max_age_hours * 3600
        for child in root.iterdir() if root.exists() else []:
            try:
                if child.is_dir() and child.stat().st_mtime < cutoff:
                    shutil.rmtree(child, ignore_errors=True)
            except OSError:
                pass
