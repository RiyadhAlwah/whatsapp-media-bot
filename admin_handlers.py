"""أوامر المشرف موجودة في admin.py وتُستدعى من handlers/messages.py بعد التحقق من رقم المشرف."""
from admin import ADMIN_HELP, AdminService

__all__ = ["ADMIN_HELP", "AdminService"]
