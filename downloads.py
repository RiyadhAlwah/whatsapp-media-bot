from __future__ import annotations
import shutil
from downloader import DownloadError
from utils import format_duration, format_size

async def process_download(ctx, chat_id: str, phone: str, url: str, audio_only: bool) -> None:
    db, downloader, wa = ctx.db, ctx.downloader, ctx.whatsapp
    platform = None
    title = None
    try:
        info = await downloader.probe(url)
        platform, title = info.platform, info.title
        await wa.send_text(chat_id,
            f"🎬 {info.title}\nالمنصة: {info.platform}\nالمدة: {format_duration(info.duration)}\n"
            f"الحجم المتوقع: {format_size(info.expected_bytes)}\n\n⏳ جارٍ {'استخراج الصوت' if audio_only else 'التحميل'}...")
        result = await downloader.download(url, audio_only)
        try:
            await wa.send_media(chat_id, result.path, f"✅ {result.info.title}")
        except Exception as exc:
            db.log_download(phone, platform, url, title, "send_failed", result.size, str(exc))
            await wa.send_text(chat_id, "تم التحميل لكن تعذّر إرسال الملف عبر واتساب، ربما حجمه كبير.")
            return
        finally:
            shutil.rmtree(result.path.parent, ignore_errors=True)
        db.log_download(phone, platform, url, title, "success", result.size)
    except DownloadError as exc:
        db.log_download(phone, platform, url, title, "failed", 0, str(exc))
        await wa.send_text(chat_id, f"⚠️ {exc}")
    except Exception as exc:
        db.log_download(phone, platform, url, title, "failed", 0, str(exc))
        await wa.send_text(chat_id, "⚠️ حدث خطأ غير متوقع أثناء المعالجة، حاول مرة أخرى.")
    finally:
        # حذف مجلدات التحميل المؤقتة الخاصة بهذه العملية يتم داخل downloader عند الفشل،
        # وعند النجاح نحذف مجلد الملف بعد الإرسال:
        pass

async def cleanup_result_dir(path) -> None:
    shutil.rmtree(path.parent, ignore_errors=True)
