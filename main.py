"""
main.py - JARVIS Ana Başlatıcı
Çekirdek ve modülleri birbirine bağlar, arayüzü başlatır.

Akış:  mikrofon / yazı → komut kuyruğu → (hızlı kural | Ollama) → modül → sonuç → arayüz + ses
Tüm komutlar tek bir işçi thread'inde sırayla çalışır; arayüz hiçbir zaman donmaz.
"""

import os
import sys
import time
import queue
import logging
import threading
import subprocess
from collections import deque
from logging.handlers import TimedRotatingFileHandler

from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import QTimer, pyqtSignal, QObject, QPoint, QLockFile

from config import (SLEEP_TIMEOUT_MINUTES, TEXT_MODE, LOG_DIR, LOG_RETENTION_DAYS, DATA_DIR,
                    CONFIRM_TIMEOUT_SECONDS, WAKE_WORDS)
from core import llm, router
from core.brain import Brain, BrainError
from core.context import ContextManager
from core.intents import quick_match
from core.memory import MemoryManager
from core.safety import SafetyGuard, is_no, is_yes
from core.tts import TTS
from modules import free_chat
from modules.app_manager import AppManager
from modules.browser_manager import BrowserManager
from modules.daily_summary import DailySummary
from modules.file_manager import FileManager
from modules.gesture_manager import GestureManager
from modules.git_manager import GitManager, resolve_repo
from modules.media_manager import MediaManager, SystemVolume
from modules.prompt_generator import PromptGenerator
from modules.terminal_manager import TerminalManager
from ui.window import JarvisWindow

logger = logging.getLogger("jarvis")


def setup_logging():
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    fmt = logging.Formatter("%(asctime)s - %(name)s - %(levelname)s - %(message)s")
    file_handler = TimedRotatingFileHandler(LOG_DIR / "jarvis.log", when="midnight",
                                            backupCount=LOG_RETENTION_DAYS, encoding="utf-8")
    file_handler.setFormatter(fmt)
    console = logging.StreamHandler()
    console.setFormatter(fmt)
    logging.basicConfig(level=logging.INFO, handlers=[console, file_handler])
    for noisy in ("httpx", "faster_whisper", "comtypes", "git"):
        logging.getLogger(noisy).setLevel(logging.WARNING)


class JarvisApp(QObject):
    """JARVIS iş mantığı ve arayüz bağlantısı."""

    # Thread'lerden arayüzü güvenle güncellemek için sinyaller
    sig_status = pyqtSignal(str)
    sig_command = pyqtSignal(str)
    sig_result = pyqtSignal(str, bool)
    sig_model_info = pyqtSignal(str, float)
    sig_camera_state = pyqtSignal(bool)
    sig_mic_state = pyqtSignal(bool)
    sig_clipboard = pyqtSignal(str)

    def __init__(self, window: JarvisWindow):
        super().__init__()
        self.window = window
        w = window
        self.sig_status.connect(w.set_status)
        self.sig_command.connect(w.set_last_command)
        self.sig_result.connect(w.set_result)
        self.sig_model_info.connect(w.set_model_info)
        self.sig_camera_state.connect(w.set_camera_state)
        self.sig_mic_state.connect(w.set_mic_state)
        self.sig_clipboard.connect(w.set_clipboard)

        w.input_command.returnPressed.connect(self.handle_text_submit)
        w.btn_send.clicked.connect(self.handle_text_submit)
        w.btn_mic.clicked.connect(self.handle_mic_toggle)
        w.btn_camera.clicked.connect(self.handle_camera_toggle)
        w.btn_stop.clicked.connect(self.handle_stop_playback)
        w.sig_stop_requested.connect(self.handle_stop_playback)
        w.btn_settings.clicked.connect(self.handle_settings_click)
        w.sig_sleep_requested.connect(self.toggle_sleep)
        w.sig_clear_mem_requested.connect(self.clear_memory)

        # Hafif modüller hemen; ağır olanlar (Whisper, Ollama ısıtma) startup thread'inde
        self.memory = MemoryManager()
        self.context = ContextManager(self.memory)
        self.tts = TTS()
        self.safety = SafetyGuard(timeout=CONFIRM_TIMEOUT_SECONDS)
        self.brain = Brain()
        self.listener = None
        volume = SystemVolume()
        self.app_manager = AppManager()
        self.terminal_manager = TerminalManager()
        self.file_manager = FileManager()
        self.browser_manager = BrowserManager()
        self.media_manager = MediaManager(volume)
        self.daily_summary = DailySummary(self.memory)
        self.prompt_generator = PromptGenerator()
        self.gesture_manager = GestureManager(on_state_change=self.sig_camera_state.emit, volume=volume)

        self.sleeping = False
        self.last_command_time = time.time()
        self._queue: queue.Queue = queue.Queue()
        threading.Thread(target=self._worker, name="commands", daemon=True).start()

        self.sleep_timer = QTimer()
        self.sleep_timer.timeout.connect(self.check_sleep_mode)
        self.sleep_timer.start(30_000)

        self.handlers = {
            "open_app": lambda p, c: self.app_manager.open_app(p.get("app", "")),
            "close_app": lambda p, c: self.app_manager.close_app(p.get("app", "")),
            "shutdown": lambda p, c: self._system(["shutdown", "/s", "/t", "60"],
                                                  "Bilgisayar 60 saniye içinde kapanacak. İptal için 'kapatmayı iptal et' de."),
            "restart": lambda p, c: self._system(["shutdown", "/r", "/t", "60"],
                                                 "Bilgisayar 60 saniye içinde yeniden başlayacak."),
            "cancel_shutdown": lambda p, c: self._system(["shutdown", "/a"], "Kapatma iptal edildi."),
            "volume_control": lambda p, c: self.media_manager.media_control(p.get("action", ""), p),
            "media_control": lambda p, c: self.media_manager.media_control(p.get("action", ""), p),
            "git_push": lambda p, c: self._git(p, c).git_push(
                p.get("message"), self.prompt_generator.generate_commit_message),
            "git_pull": lambda p, c: self._git(p, c).git_pull(),
            "git_status": lambda p, c: self._git(p, c).git_status(),
            "git_fetch": lambda p, c: self._git(p, c).git_fetch(),
            "run_terminal": lambda p, c: self.terminal_manager.run_command(p.get("command", "")),
            "open_browser": lambda p, c: self.browser_manager.open(p.get("url") or p.get("site") or ""),
            "organize_files": lambda p, c: self.file_manager.organize_desktop(),
            "summarize_file": lambda p, c: self.file_manager.summarize_file(p.get("path") or p.get("file", "")),
            "create_readme": lambda p, c: self.file_manager.create_readme(self._repo_path(p, c)),
            "generate_prompt": lambda p, c: self.prompt_generator.generate_project_prompt(self._repo_path(p, c)),
            "daily_summary": lambda p, c: {"success": True, "message": self.daily_summary.generate_summary()},
            "camera_on": lambda p, c: self.gesture_manager.start(),
            "camera_off": lambda p, c: self.gesture_manager.stop(),
        }

    # ── Başlangıç ────────────────────────────────────────────────────────────
    def startup_sequence(self):
        """Ağır yüklemeleri arayüzü kilitlemeden yapar."""
        self.sig_status.emit("Yükleniyor...")
        warnings = []
        if not self.brain.warm_up():
            warnings.append(f"{llm.provider_name()}'ye ulaşılamadı. Basit komutlar yine çalışır. "
                            "(Ollama: 'ollama serve' çalışıyor mu? API: anahtar / internet?)")

        if TEXT_MODE:
            self._start_text_input_loop()
        else:
            try:
                from core.listener import Listener
                self.listener = Listener()
                self.listener.start_listening(self.on_voice, on_stop_word=self.tts.stop)
            except Exception as e:
                logger.error(f"Ses tanıma başlatılamadı: {e}")
                warnings.append(f"Mikrofon/Whisper başlatılamadı ({e}). Yazılı komut kullanabilirsin.")
                self.listener = None
        self.sig_mic_state.emit(self.listener is not None)

        if warnings:
            self.sig_result.emit("\n".join(warnings), False)
        else:
            self.sig_result.emit("Hazır. Konuş ya da yaz.", True)
        self.sig_status.emit(self._idle_status())
        self.tts.speak_async("JARVIS hazır.")

    def _start_text_input_loop(self):
        def _loop():
            print("\n" + "=" * 50 + "\n  JARVIS - Metin Giriş Modu ('çık' ile kapat)\n" + "=" * 50 + "\n")
            while True:
                try:
                    text = input("Komut: ").strip()
                except (EOFError, KeyboardInterrupt):
                    os._exit(0)
                if text.lower() in ("çık", "exit", "quit", "q"):
                    os._exit(0)
                if text:
                    self.enqueue(text, "text")
        threading.Thread(target=_loop, daemon=True).start()

    # ── Durum yardımcıları ───────────────────────────────────────────────────
    def _idle_status(self) -> str:
        if self.sleeping:
            return "Uykuda"
        if self.listener is None or self.listener.is_paused:
            return "Mikrofon kapalı"
        return "Dinleniyor..."

    def check_sleep_mode(self):
        if self.sleeping or SLEEP_TIMEOUT_MINUTES <= 0:
            return
        if time.time() - self.last_command_time > SLEEP_TIMEOUT_MINUTES * 60:
            self.set_sleeping(True, announce="Uzun süredir komut gelmedi. Uyku moduna geçiyorum. "
                                             "Uyandırmak için Jarvis de.")

    def set_sleeping(self, value: bool, announce: str | None = None):
        self.sleeping = value
        if not value:
            self.last_command_time = time.time()
        self.sig_status.emit(self._idle_status())
        if announce:
            self.tts.speak_async(announce)

    # ── Komut girişi ─────────────────────────────────────────────────────────
    def enqueue(self, text: str, source: str):
        self._queue.put((text, source))

    def on_voice(self, text: str):
        """Listener thread'inden çağrılır; hızlı döner."""
        from core.listener import is_echo
        if self.tts.is_speaking:
            if is_echo(text, self.tts.current_text):
                logger.debug(f"Yankı yok sayıldı: '{text}'")
                return
            self.tts.stop()  # kullanıcı araya girdi
        self.enqueue(text, "voice")

    def _worker(self):
        while True:
            text, source = self._queue.get()
            try:
                self.process_command(text, source)
            except Exception as e:
                logger.exception(f"Komut işlenemedi: {e}")
                self._report({"success": False, "message": "Komutu işlerken bir sorun oluştu."})
            finally:
                self.sig_status.emit(self._idle_status())

    # ── Ana akış ─────────────────────────────────────────────────────────────
    def process_command(self, text: str, source: str = "text"):
        text = text.strip()
        if not text:
            return

        if self.sleeping:
            if source == "voice" and not any(w in text.lower() for w in WAKE_WORDS):
                return  # uykudayken yalnız uyandırma kelimesi dinlenir
            self.set_sleeping(False)
            if source == "voice" and len(text.split()) <= 2:
                self.sig_command.emit(text)
                self._report({"success": True, "message": "Sizi dinliyorum."})
                return
        self.last_command_time = time.time()
        self.sig_command.emit(text)
        self.sig_status.emit("İşleniyor...")
        start = time.time()

        # 1) Bekleyen tehlikeli işlem varsa bu cevap onu onaylar ya da iptal eder
        state, pending = self.safety.resolve(text)
        if state == "confirmed":
            result = self.execute_action(pending.action, pending.params)
            self._finish(pending.raw_text, pending.action, pending.params, result, "onay", start)
            return
        if state == "cancelled" and is_no(text):
            self._report({"success": True, "message": "İşlem iptal edildi."})
            return

        # 2) Hızlı kural → 3) Ollama
        ctx = self.context.get_context_summary()
        parsed = quick_match(text)
        model_label = "kural"
        if parsed is None:
            try:
                parsed = self.brain.think(text, context=ctx)
                model_label = self.brain.model
            except BrainError as e:
                result = free_chat.execute(text) if free_chat.is_search(text) or free_chat.is_open(text) else {
                    "success": False, "message": str(e)}
                self._finish(text, "free_chat", {}, result, "çevrimdışı", start)
                return

        action, params = parsed.get("action", "free_chat"), parsed.get("params", {}) or {}
        route = router.route(action)

        if route["module"] == "free_chat":
            if not (free_chat.is_search(text) or free_chat.is_open(text)):
                model_label = route["model_name"]  # sohbet büyük modelle yapılır
            result = free_chat.execute(text)
        elif self.safety.requires_confirm(action):
            self.sig_status.emit("Onay Bekleniyor...")
            question = self.safety.request(action, params, text)
            # Soru sorulmadan önce söylenip kuyrukta bekleyen "evet" onay sayılmaz
            with self._queue.mutex:
                self._queue.queue = deque(i for i in self._queue.queue if not is_yes(i[0]))
            self._report({"success": True, "message": question})
            # Süre soru okunduktan sonra başlar; uzun komut okunurken onay süresi dolmasın
            self.safety.pending.expires_at = time.time() + CONFIRM_TIMEOUT_SECONDS
            return
        else:
            result = self.execute_action(action, params, ctx)
        self._finish(text, action, params, result, model_label, start)

    def execute_action(self, action: str, params: dict, ctx: dict | None = None) -> dict:
        handler = self.handlers.get(action)
        if not handler:
            return {"success": False, "message": f"Desteklenmeyen eylem: {action}"}
        ctx = ctx or self.context.get_context_summary()
        try:
            return handler(params, ctx) or {"success": True, "message": "Tamamlandı."}
        except Exception as e:
            logger.exception(f"{action} hatası: {e}")
            return {"success": False, "message": f"İşlem başarısız: {e}"}

    def _finish(self, text, action, params, result, model_label, start):
        elapsed = time.time() - start
        self.sig_model_info.emit(model_label, elapsed)
        self.memory.save_command(raw_text=text, action=action, params=params,
                                 result=str(result.get("message", "")), model_used=model_label,
                                 response_time=elapsed)
        self._report(result)

    def _report(self, result: dict):
        """Sonucu arayüze yazar, gerekirse panoya kopyalar ve sesli okur."""
        ok = bool(result.get("success"))
        message = result.get("message") or ("Tamamlandı." if ok else "Hata oluştu.")
        self.sig_result.emit(result.get("display") or message, ok)
        if result.get("clipboard"):
            self.sig_clipboard.emit(result["clipboard"])
        self.sig_status.emit("Konuşuyor...")
        self.tts.speak(message)

    # ── Yardımcılar ──────────────────────────────────────────────────────────
    @staticmethod
    def _system(cmd: list[str], message: str) -> dict:
        r = subprocess.run(cmd, capture_output=True, text=True,
                           creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
        if r.returncode != 0:
            return {"success": False, "message": (r.stderr or r.stdout or "Komut başarısız.").strip()}
        return {"success": True, "message": message}

    @staticmethod
    def _repo_path(params: dict, ctx: dict) -> str:
        return resolve_repo(params.get("repo") or params.get("path"), ctx.get("active_project"))

    def _git(self, params: dict, ctx: dict) -> GitManager:
        return GitManager(self._repo_path(params, ctx))

    # ── Arayüz olayları ──────────────────────────────────────────────────────
    def handle_text_submit(self):
        text = self.window.input_command.text().strip()
        if not text:
            return
        self.window.input_command.remember(text)
        self.window.input_command.clear()
        self.enqueue(text, "text")

    def handle_mic_toggle(self):
        if self.listener is None:
            self.sig_result.emit("Mikrofon kullanılamıyor (Whisper yüklenemedi ya da TEXT_MODE açık).", False)
            return
        if self.listener.is_paused:
            self.listener.resume()
        else:
            self.listener.pause()
        self.sig_mic_state.emit(not self.listener.is_paused)
        self.sig_status.emit(self._idle_status())

    def handle_camera_toggle(self):
        res = self.gesture_manager.stop() if self.gesture_manager.is_running else self.gesture_manager.start()
        self.sig_result.emit(res["message"], res["success"])

    def handle_stop_playback(self):
        self.tts.stop()
        self.sig_status.emit(self._idle_status())

    def handle_settings_click(self):
        pos = self.window.btn_settings.mapToGlobal(QPoint(0, 0))
        self.window.show_settings_menu(QPoint(pos.x() - 100, pos.y() - 150))

    def toggle_sleep(self):
        if self.sleeping:
            self.set_sleeping(False, announce="Sizi dinliyorum.")
        else:
            self.set_sleeping(True, announce="Uyku moduna geçiyorum.")

    def clear_memory(self):
        try:
            self.memory.clear_history()
            self.brain.clear_history()
            free_chat.clear_history()
            self.sig_result.emit("Hafıza temizlendi.", True)
            self.tts.speak_async("Hafıza temizlendi.")
        except Exception as e:
            logger.error(f"Hafıza temizlenemedi: {e}")
            self.sig_result.emit("Hafıza temizlenemedi.", False)

    def shutdown(self):
        """Uygulama kapanırken kamera, mikrofon ve sesi bırakır."""
        self.gesture_manager.stop()
        if self.listener:
            self.listener.stop_listening()
        self.tts.stop()


def main():
    setup_logging()
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)  # tepsiye gizlenince kapanmasın

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    lock = QLockFile(str(DATA_DIR / "jarvis.lock"))
    if not lock.tryLock(100):
        logger.error("JARVIS zaten çalışıyor.")
        sys.exit(0)

    window = JarvisWindow()
    jarvis = JarvisApp(window)
    app.aboutToQuit.connect(jarvis.shutdown)
    window.show()
    threading.Thread(target=jarvis.startup_sequence, name="startup", daemon=True).start()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
