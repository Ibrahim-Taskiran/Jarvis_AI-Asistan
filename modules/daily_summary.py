"""
modules/daily_summary.py - Günlük Özet Modülü
Bugünkü komut sayısını ve değişiklik bekleyen projeleri özetler.
"""

import logging

from config import DEFAULT_GIT_PATH
from core.memory import MemoryManager
from modules.git_manager import GitManager, list_repos

logger = logging.getLogger(__name__)


class DailySummary:
    """Günlük komut geçmişi ve proje durumları."""

    def __init__(self, memory_manager: MemoryManager = None, root: str = DEFAULT_GIT_PATH):
        self.memory = memory_manager or MemoryManager()
        self.root = root

    def generate_summary(self) -> str:
        parts = [f"Bugün {self.memory.count_today()} komut verdin."]
        dirty = []
        for path in list_repos(self.root):
            try:
                n = len(GitManager(str(path)).changed_files())
                if n:
                    dirty.append(f"{path.name} ({n})")
            except Exception as e:
                logger.debug(f"Proje okunamadı ({path.name}): {e}")
        if dirty:
            parts.append(f"Commit bekleyen projeler: {', '.join(dirty[:8])}.")
        else:
            parts.append("Tüm projeler temiz.")
        return " ".join(parts)

    def speak_summary(self, tts):
        tts.speak(self.generate_summary())
