from __future__ import annotations
import asyncio
import shutil
import uuid
from dataclasses import dataclass
from pathlib import Path

from utils import detect_platform

class DownloadError(Exception):
    pass

@dataclass
class MediaInfo:
    platform: str
    title: str
    duration: int | None
    thumbnail: str | None
    expected_bytes: int | None

@dataclass
class DownloadResult:
    path: Path
    info: MediaInfo
    size: int

class Downloader:
    """محرك تحميل مستقل عن واتساب. محتوى عام فقط؛ لا يتجاوز حماية المنصات."""
    def __init__(self, downloads_dir: Path, max_file_mb: int):
        self.dir = downloads_dir
        self.max_bytes = max_file_mb * 1024 * 1024

    def set_max_mb(self, mb: int) -> None:
        self.max_bytes = mb * 1024 * 1024

    def _ydl_opts(self, job_dir: Path, audio_only: bool) -> dict:
        opts = {
            "noplaylist": True, "quiet": True, "no_warnings": True,
            "max_filesize": self.max_bytes,
            "outtmpl": str(job_dir / "%(title).80s.%(ext)s"),
            "restrictfilenames": True, "socket_timeout": 30, "retries": 3,
        }
        if audio_only:
            opts.update({"format": "bestaudio/best",
                         "postprocessors": [{"key": "FFmpegExtractAudio", "preferredcodec": "mp3",
                                             "preferredquality": "192"}]})
        else:
            opts.update({"format": "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best",
                         "merge_output_format": "mp4"})
        return opts

    @staticmethod
    def _info_from(platform: str, data: dict) -> MediaInfo:
        expected = data.get("filesize") or data.get("filesize_approx")
        if not expected and data.get("requested_formats"):
            expected = sum(f.get("filesize") or f.get("filesize_approx") or 0
                           for f in data["requested_formats"]) or None
        return MediaInfo(platform, data.get("title") or "بدون عنوان", data.get("duration"),
                         data.get("thumbnail"), expected)

    def probe_sync(self, url: str) -> MediaInfo:
        platform = detect_platform(url)
        if not platform:
            raise DownloadError("المنصة غير مدعومة. أرسل رابطًا من YouTube أو TikTok أو Instagram أو Facebook.")
        try:
            from yt_dlp import YoutubeDL
            from yt_dlp.utils import DownloadError as YtdlpError
        except ImportError as exc:
            raise DownloadError("yt-dlp غير مثبت. شغّل سكربت التثبيت.") from exc
        try:
            with YoutubeDL({"quiet": True, "no_warnings": True, "noplaylist": True}) as ydl:
                data = ydl.extract_info(url, download=False)
        except YtdlpError as exc:
            raise DownloadError(self._friendly(str(exc))) from exc
        if data.get("is_private"):
            raise DownloadError("هذا المحتوى خاص، ولا يمكن تحميله.")
        info = self._info_from(platform, data)
        if info.expected_bytes and info.expected_bytes > self.max_bytes:
            raise DownloadError("حجم الملف أكبر من الحد المسموح.")
        return info

    def download_sync(self, url: str, audio_only: bool = False) -> DownloadResult:
        platform = detect_platform(url)
        if not platform:
            raise DownloadError("المنصة غير مدعومة.")
        if not shutil.which("ffmpeg"):
            raise DownloadError("FFmpeg غير مثبت على الجهاز.")
        from yt_dlp import YoutubeDL
        from yt_dlp.utils import DownloadError as YtdlpError
        job_dir = self.dir / uuid.uuid4().hex
        job_dir.mkdir(parents=True, exist_ok=True)
        try:
            with YoutubeDL(self._ydl_opts(job_dir, audio_only)) as ydl:
                data = ydl.extract_info(url, download=True)
            files = [p for p in job_dir.iterdir() if p.is_file()]
            if not files:
                raise DownloadError("فشل التحميل: لم ينتج أي ملف.")
            path = max(files, key=lambda p: p.stat().st_size)
            size = path.stat().st_size
            if size > self.max_bytes:
                raise DownloadError("حجم الملف أكبر من الحد المسموح لإرساله عبر واتساب.")
            return DownloadResult(path, self._info_from(platform, data), size)
        except DownloadError:
            shutil.rmtree(job_dir, ignore_errors=True)
            raise
        except YtdlpError as exc:
            shutil.rmtree(job_dir, ignore_errors=True)
            raise DownloadError(self._friendly(str(exc))) from exc
        except Exception as exc:
            shutil.rmtree(job_dir, ignore_errors=True)
            raise DownloadError(f"فشل التحميل: {exc}") from exc

    @staticmethod
    def _friendly(message: str) -> str:
        low = message.lower()
        if "private" in low or "login" in low or "sign in" in low:
            return "المحتوى خاص أو يحتاج تسجيل دخول، ولا يمكن تحميله."
        if "unavailable" in low or "not found" in low or "404" in low:
            return "الفيديو غير متاح أو تم حذفه."
        if "unsupported url" in low:
            return "الرابط غير صحيح أو المنصة غير مدعومة."
        if "max-filesize" in low or "larger than" in low:
            return "حجم الملف أكبر من الحد المسموح."
        return "فشل التحميل. تأكد أن الرابط صحيح والمحتوى عام، ثم حاول مرة أخرى."

    async def probe(self, url: str) -> MediaInfo:
        return await asyncio.to_thread(self.probe_sync, url)

    async def download(self, url: str, audio_only: bool = False) -> DownloadResult:
        return await asyncio.to_thread(self.download_sync, url, audio_only)
