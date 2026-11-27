"""
core/safety.py - JARVIS Güvenlik Modülü
Tehlikeli komutlar için onay mekanizması.

Onay, mikrofonu ikinci kez açmadan "bekleyen işlem" olarak tutulur:
bir sonraki sesli ya da yazılı cevap (evet / hayır) işlemi onaylar ya da iptal eder.
"""

import re
import time
import logging
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)

DANGEROUS_ACTIONS = {"shutdown", "restart", "delete_file", "organize_files",
                     "git_force_push", "force_push", "run_terminal"}

_YES = re.compile(r"\b(evet|onaylıyorum|onayla|eminim|tamam|yap|olur|yes)\b")
_NO = re.compile(r"\b(hayır|hayir|iptal|vazgeç|vazgec|yapma|dur|no)\b")


def is_yes(text: str) -> bool:
    t = text.lower()
    return bool(_YES.search(t)) and not _NO.search(t)


def is_no(text: str) -> bool:
    return bool(_NO.search(text.lower()))


@dataclass
class PendingAction:
    action: str
    params: dict
    raw_text: str
    expires_at: float = field(default=0.0)

    def expired(self) -> bool:
        return time.time() > self.expires_at


class SafetyGuard:
    """Tehlikeli işlemler için onay yönetimi."""

    def __init__(self, timeout: float = 15.0):
        self.timeout = timeout
        self.pending: PendingAction | None = None

    def requires_confirm(self, action: str) -> bool:
        return action in DANGEROUS_ACTIONS

    def request(self, action: str, params: dict, raw_text: str) -> str:
        """İşlemi onay kuyruğuna alır, kullanıcıya sorulacak metni döndürür."""
        self.pending = PendingAction(action, params, raw_text, time.time() + self.timeout)
        logger.info(f"Onay bekleniyor: {action}")
        return "Bu işlemi yapmak istediğinden emin misin? Evet ya da hayır de."

    def resolve(self, text: str) -> tuple[str, PendingAction | None]:
        """
        Bekleyen işlem varken gelen cevabı değerlendirir.

        Returns:
            ("confirmed", pending) | ("cancelled", pending) | ("expired", pending) | ("none", None)
            "cancelled" ayrıca evet/hayır dışı bir cevap gelince de döner (yeni komut sayılır).
        """
        pending = self.pending
        if pending is None:
            return "none", None
        self.pending = None
        if pending.expired():
            logger.info(f"Onay zaman aşımı: {pending.action}")
            return "expired", pending
        if is_yes(text):
            logger.info(f"İşlem onaylandı: {pending.action}")
            return "confirmed", pending
        logger.info(f"İşlem iptal edildi: {pending.action}")
        return "cancelled", pending
