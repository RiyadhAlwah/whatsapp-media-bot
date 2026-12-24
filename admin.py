from __future__ import annotations
from utils import normalize_phone

ADMIN_HELP = """لوحة المشرف:
/admin stats - الإحصائيات
/admin users - المستخدمون والنشطون
/admin platforms - إحصائيات المنصات
/admin logs - آخر العمليات
/admin ban 9665xxxx - حظر
/admin unban 9665xxxx - إلغاء الحظر
/admin broadcast نص الرسالة - رسالة جماعية
/admin setlimit 64 - الحد الأقصى بالميجابايت
/admin pause - إيقاف استقبال الطلبات
/admin resume - تشغيل استقبال الطلبات"""

class AdminService:
    def __init__(self, db, config, downloader, whatsapp):
        self.db, self.config, self.downloader, self.whatsapp = db, config, downloader, whatsapp

    def is_admin(self, phone: str) -> bool:
        return bool(self.config.admin_phone) and phone == self.config.admin_phone

    async def handle(self, chat_id: str, text: str) -> str:
        parts = text.strip().split(maxsplit=2)
        cmd = parts[1].lower() if len(parts) > 1 else "help"
        arg = parts[2] if len(parts) > 2 else ""
        s = self.db.stats()
        if cmd == "stats":
            return (f"📊 الإحصائيات\nالمستخدمون: {s['users']}\nالنشطون (7 أيام): {s['active_7d']}\n"
                    f"التحميلات: {s['downloads']} (ناجحة {s['success']} / فاشلة {s['failed']})\nالمحظورون: {s['banned']}")
        if cmd == "users":
            return f"المستخدمون: {s['users']}\nالنشطون خلال 7 أيام: {s['active_7d']}\nالمحظورون: {s['banned']}"
        if cmd == "platforms":
            if not s["platforms"]:
                return "لا توجد تحميلات بعد."
            return "إحصائيات المنصات:\n" + "\n".join(f"• {k}: {v}" for k, v in s["platforms"].items())
        if cmd == "logs":
            rows = self.db.recent_logs(10)
            if not rows:
                return "لا توجد عمليات بعد."
            return "آخر العمليات:\n" + "\n".join(
                f"• {r['created_at'][:16]} | {r['platform'] or '-'} | {r['status']} | {r['phone']}" for r in rows)
        if cmd in ("ban", "unban"):
            phone = normalize_phone(arg)
            if not phone:
                return "أرسل الرقم: /admin ban 9665xxxxxxxx"
            self.db.set_banned(phone, cmd == "ban")
            return f"تم {'حظر' if cmd == 'ban' else 'إلغاء حظر'} {phone}."
        if cmd == "broadcast":
            if not arg:
                return "أرسل نص الرسالة بعد الأمر."
            sent = 0
            for phone in self.db.all_phones():
                try:
                    await self.whatsapp.send_text(f"{phone}@c.us", arg)
                    sent += 1
                except Exception:
                    pass
            return f"تم إرسال الرسالة إلى {sent} مستخدم."
        if cmd == "setlimit":
            try:
                mb = int(arg)
                assert 1 <= mb <= 2048
            except (ValueError, AssertionError):
                return "أرسل رقمًا صحيحًا بالميجابايت، مثال: /admin setlimit 64"
            self.db.set_setting("max_file_mb", str(mb))
            self.downloader.set_max_mb(mb)
            return f"تم تعيين الحد الأقصى إلى {mb} MB."
        if cmd == "pause":
            self.db.set_setting("accepting", "0")
            return "تم إيقاف استقبال طلبات التحميل."
        if cmd == "resume":
            self.db.set_setting("accepting", "1")
            return "تم تشغيل استقبال طلبات التحميل."
        return ADMIN_HELP
