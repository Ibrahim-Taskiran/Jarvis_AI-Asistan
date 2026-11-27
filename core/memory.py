"""
core/memory.py - JARVIS Hafıza Yöneticisi
Kullanıcı komutlarını SQLite veritabanına kaydeder ve geçmişi yönetir.
"""

import sqlite3
import json
import logging
import threading
from pathlib import Path
from datetime import datetime, date

from config import DB_PATH

logger = logging.getLogger(__name__)


class MemoryManager:
    """Komut geçmişini SQLite veritabanında saklayan sınıf (thread-safe)."""

    def __init__(self, db_path: str | Path = DB_PATH):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._init_db()

    def _get_conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=5)
        conn.row_factory = sqlite3.Row
        return conn

    def _run(self, query: str, args: tuple = (), fetch: str | None = None):
        """Sorguyu kilit altında çalıştırır. fetch: None | 'one' | 'all'."""
        with self._lock:
            conn = self._get_conn()
            try:
                with conn:
                    cur = conn.execute(query, args)
                    if fetch == "one":
                        return cur.fetchone()
                    if fetch == "all":
                        return cur.fetchall()
                    return None
            finally:
                conn.close()

    def _init_db(self):
        try:
            self._run('''
                CREATE TABLE IF NOT EXISTS commands (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT,
                    raw_text TEXT,
                    action TEXT,
                    params TEXT,
                    result TEXT,
                    model_used TEXT,
                    response_time REAL
                )
            ''')
            self._run("CREATE INDEX IF NOT EXISTS idx_commands_ts ON commands(timestamp)")
        except Exception as e:
            logger.error(f"Veritabanı başlatılırken hata: {e}")

    def save_command(self, raw_text: str, action: str, params: dict, result: str,
                     model_used: str, response_time: float):
        params_str = json.dumps(params or {}, ensure_ascii=False)
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        try:
            self._run(
                "INSERT INTO commands (timestamp, raw_text, action, params, result, model_used, response_time) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (timestamp, raw_text, action, params_str, result, model_used, response_time),
            )
        except Exception as e:
            logger.error(f"Komut kaydedilirken hata: {e}")

    def get_last_command(self) -> dict | None:
        try:
            row = self._run("SELECT * FROM commands ORDER BY id DESC LIMIT 1", fetch="one")
            return dict(row) if row else None
        except Exception as e:
            logger.error(f"Son komut alınırken hata: {e}")
            return None

    def get_history(self, limit: int = 10) -> list[dict]:
        try:
            rows = self._run("SELECT * FROM commands ORDER BY id DESC LIMIT ?", (limit,), fetch="all")
            return [dict(r) for r in rows]
        except Exception as e:
            logger.error(f"Geçmiş alınırken hata: {e}")
            return []

    def count_today(self) -> int:
        """Bugün çalıştırılan komut sayısı."""
        try:
            row = self._run("SELECT COUNT(*) FROM commands WHERE timestamp LIKE ?",
                            (f"{date.today().isoformat()}%",), fetch="one")
            return row[0] if row else 0
        except Exception as e:
            logger.error(f"Komut sayısı alınırken hata: {e}")
            return 0

    def clear_history(self):
        self._run("DELETE FROM commands")
        logger.info("Komut geçmişi temizlendi.")

    def get_last_opened_app(self) -> str | None:
        try:
            row = self._run("SELECT params FROM commands WHERE action = 'open_app' ORDER BY id DESC LIMIT 1",
                            fetch="one")
            if row and row[0]:
                return json.loads(row[0]).get("app")
        except Exception as e:
            logger.error(f"Son açılan uygulama bulunurken hata: {e}")
        return None
