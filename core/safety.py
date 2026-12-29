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

_YES_WORDS = {"evet", "onaylıyorum", "onayla", "eminim", "tamam", "yap", "olur", "yes"}
_FILLERS = {"jarvis", "lütfen", "hadi", "tabii"}
_NO = re.compile(r"\b(hayır|hayir|iptal|vazgeç|vazgec|yapma|dur|no)\b")


def _lower(text: str) -> str:
    return text.replace("İ", "i").lower()  # "İ".lower() iki karakter üretir, "İptal" eşleşmez


def is_yes(text: str) -> bool:
    """Yalnız cümlenin tamamı onaysa True; "tamam spotify aç" yeni bir komuttur."""
    words = set(re.findall(r"\w+", _lower(text))) - _FILLERS
    return bool(words) and words <= _YES_WORDS


def is_no(text: str) -> bool:
    return bool(_NO.search(_lower(text)))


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
        question = "Bu işlemi yapmak istediğinden emin misin? Evet ya da hayır de."
        if action == "run_terminal":
            # Tek satır: Piper çok satırlı metnin yalnız son satırını okur
            question = f"Şu komut çalıştırılacak: «{params.get('command', '')}» {question}"
        return question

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
