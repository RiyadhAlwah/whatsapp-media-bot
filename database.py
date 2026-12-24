from __future__ import annotations
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path

def _now() -> str:
    return datetime.now(timezone.utc).isoformat()

class Database:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.lock = threading.Lock()
        self._init()

    def _init(self) -> None:
        with self.lock, self.conn:
            self.conn.executescript("""
            CREATE TABLE IF NOT EXISTS users(
              phone TEXT PRIMARY KEY, first_seen TEXT NOT NULL, last_seen TEXT NOT NULL,
              downloads INTEGER NOT NULL DEFAULT 0, failures INTEGER NOT NULL DEFAULT 0,
              banned INTEGER NOT NULL DEFAULT 0, total_bytes INTEGER NOT NULL DEFAULT 0,
              last_request_at TEXT);
            CREATE TABLE IF NOT EXISTS downloads_log(
              id INTEGER PRIMARY KEY AUTOINCREMENT, phone TEXT NOT NULL, platform TEXT,
              url TEXT NOT NULL, title TEXT, status TEXT NOT NULL, file_bytes INTEGER DEFAULT 0,
              error TEXT, created_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);
            INSERT OR IGNORE INTO settings(key,value) VALUES('accepting','1');
            """)

    def touch_user(self, phone: str) -> sqlite3.Row:
        now = _now()
        with self.lock, self.conn:
            self.conn.execute(
                "INSERT INTO users(phone,first_seen,last_seen) VALUES(?,?,?) "
                "ON CONFLICT(phone) DO UPDATE SET last_seen=excluded.last_seen", (phone, now, now))
            return self.conn.execute("SELECT * FROM users WHERE phone=?", (phone,)).fetchone()

    def get_user(self, phone: str):
        with self.lock:
            return self.conn.execute("SELECT * FROM users WHERE phone=?", (phone,)).fetchone()

    def set_banned(self, phone: str, banned: bool) -> None:
        self.touch_user(phone)
        with self.lock, self.conn:
            self.conn.execute("UPDATE users SET banned=? WHERE phone=?", (1 if banned else 0, phone))

    def mark_request(self, phone: str) -> None:
        with self.lock, self.conn:
            self.conn.execute("UPDATE users SET last_request_at=? WHERE phone=?", (_now(), phone))

    def today_count(self, phone: str) -> int:
        day = datetime.now(timezone.utc).date().isoformat()
        with self.lock:
            row = self.conn.execute(
                "SELECT COUNT(*) c FROM downloads_log WHERE phone=? AND substr(created_at,1,10)=?",
                (phone, day)).fetchone()
            return int(row["c"])

    def log_download(self, phone, platform, url, title, status, file_bytes=0, error=None) -> None:
        with self.lock, self.conn:
            self.conn.execute(
                "INSERT INTO downloads_log(phone,platform,url,title,status,file_bytes,error,created_at) VALUES(?,?,?,?,?,?,?,?)",
                (phone, platform, url, title, status, int(file_bytes or 0), error, _now()))
            if status == "success":
                self.conn.execute("UPDATE users SET downloads=downloads+1,total_bytes=total_bytes+? WHERE phone=?",
                                  (int(file_bytes or 0), phone))
            else:
                self.conn.execute("UPDATE users SET failures=failures+1 WHERE phone=?", (phone,))

    def stats(self) -> dict:
        with self.lock:
            q = lambda sql: self.conn.execute(sql).fetchone()[0]
            platforms = self.conn.execute(
                "SELECT COALESCE(platform,'?') p,COUNT(*) c FROM downloads_log GROUP BY p ORDER BY c DESC").fetchall()
            return {
                "users": q("SELECT COUNT(*) FROM users"),
                "active_7d": q("SELECT COUNT(*) FROM users WHERE last_seen>=datetime('now','-7 days')"),
                "downloads": q("SELECT COUNT(*) FROM downloads_log"),
                "success": q("SELECT COUNT(*) FROM downloads_log WHERE status='success'"),
                "failed": q("SELECT COUNT(*) FROM downloads_log WHERE status!='success'"),
                "banned": q("SELECT COUNT(*) FROM users WHERE banned=1"),
                "platforms": {r["p"]: r["c"] for r in platforms},
            }

    def all_phones(self) -> list[str]:
        with self.lock:
            return [r[0] for r in self.conn.execute("SELECT phone FROM users WHERE banned=0")]

    def recent_logs(self, limit: int = 10) -> list[sqlite3.Row]:
        with self.lock:
            return self.conn.execute("SELECT * FROM downloads_log ORDER BY id DESC LIMIT ?", (limit,)).fetchall()

    def get_setting(self, key: str, default: str = "") -> str:
        with self.lock:
            row = self.conn.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
            return row[0] if row else default

    def set_setting(self, key: str, value: str) -> None:
        with self.lock, self.conn:
            self.conn.execute("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                              (key, value))
