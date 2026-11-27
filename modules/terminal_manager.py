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
    """Sistem komutları, sanal ortam ve pip işlemleri."""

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

    def update_pip(self) -> dict:
        res = self.run_command("python -m pip install --upgrade pip", timeout=300)
        return {"success": res["success"],
                "message": "Pip güncellendi." if res["success"] else "Pip güncellenemedi."}

    def create_venv(self, name: str = "venv", cwd: str | None = None) -> dict:
        res = self.run_command(f'python -m venv "{name}"', cwd=cwd, timeout=300)
        return {"success": res["success"],
                "message": f"'{name}' sanal ortamı oluşturuldu." if res["success"] else "Sanal ortam oluşturulamadı."}

    def create_requirements(self, cwd: str | None = None) -> dict:
        res = self.run_command("pip freeze > requirements.txt", cwd=cwd)
        return {"success": res["success"],
                "message": "requirements.txt oluşturuldu." if res["success"] else "requirements.txt oluşturulamadı."}
