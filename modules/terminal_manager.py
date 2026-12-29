"""
modules/terminal_manager.py - Terminal Yöneticisi
Shell komutlarını zaman aşımı ile çalıştırır. Komutlar onay gerektirir (core/safety.py).
"""

import os
import subprocess
import logging

from config import TERMINAL_TIMEOUT_SECONDS, BASE_DIR

logger = logging.getLogger(__name__)


class TerminalManager:
    """Kullanıcının onayladığı sistem komutlarını çalıştırır."""

    def run_command(self, cmd: str, cwd: str | None = None, timeout: int = TERMINAL_TIMEOUT_SECONDS) -> dict:
        if not cmd or not cmd.strip():
            return {"success": False, "message": "Çalıştırılacak komut yok."}
        try:
            result = subprocess.run(
                cmd, shell=True, capture_output=True, text=True, encoding="utf-8", errors="replace",
                cwd=cwd or str(BASE_DIR), timeout=timeout,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
            )
            out = (result.stdout or "").strip()
            err = (result.stderr or "").strip()
            if result.returncode == 0:
                return {"success": True, "message": "Komut çalıştırıldı.", "output": out,
                        "display": f"$ {cmd}\n{out[-1500:]}" if out else None}
            return {"success": False, "message": f"Komut hata verdi (kod {result.returncode}).",
                    "error": err, "display": f"$ {cmd}\n{(err or out)[-1500:]}"}
        except subprocess.TimeoutExpired:
            return {"success": False, "message": f"Komut {timeout} saniyede bitmedi, durduruldu."}
        except Exception as e:
            logger.error(f"Komut çalıştırma hatası: {e}")
            return {"success": False, "message": f"Komut çalıştırılamadı: {e}"}
