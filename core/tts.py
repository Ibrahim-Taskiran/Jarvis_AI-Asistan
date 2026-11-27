"""
core/tts.py - Metin okuma (Text-to-Speech) Modülü
Piper TTS kullanır; Piper yoksa pyttsx3'e düşer.

Tüm konuşmalar tek bir arka plan thread'inde sırayla çalışır.
Bu sayede aynı anda iki ses çalmaz ve pyttsx3 (COM) tek thread'de kalır.
"""

import os
import queue
import logging
import tempfile
import threading
import subprocess
import wave

try:
    import winsound
except ImportError:  # Windows dışı
    winsound = None

from config import BASE_DIR

logger = logging.getLogger(__name__)

PIPER_DIR = BASE_DIR / "piper"
PIPER_EXE = PIPER_DIR / "piper.exe"
VOICE_MODEL = PIPER_DIR / "voices" / "tr_TR-dfki-medium.onnx"


class TTS:
    """Sıralı, durdurulabilir metin okuma motoru."""

    def __init__(self):
        self.use_piper = PIPER_EXE.exists() and VOICE_MODEL.exists() and winsound is not None
        self.engine = None
        self.current_text = ""
        self.is_speaking = False
        self._current_process: subprocess.Popen | None = None
        self._stop_event = threading.Event()
        self._queue: queue.Queue = queue.Queue()
        threading.Thread(target=self._worker, name="tts", daemon=True).start()
        logger.info("TTS Motoru: " + ("Piper (tr_TR-dfki-medium)" if self.use_piper else "pyttsx3 (Piper bulunamadı)"))

    # ── Genel API ────────────────────────────────────────────────────────────
    def speak(self, text: str):
        """Metni okur ve bitene (ya da durdurulana) kadar bekler."""
        if not text:
            return
        done = threading.Event()
        self._queue.put((text, done))
        done.wait()

    def speak_async(self, text: str):
        """Metni kuyruğa ekler, beklemez."""
        if text:
            self._queue.put((text, None))

    def stop(self):
        """Çalan sesi keser ve kuyruktaki bekleyen metinleri atar."""
        self._stop_event.set()
        try:
            while True:
                _, done = self._queue.get_nowait()
                if done:
                    done.set()
        except queue.Empty:
            pass
        proc = self._current_process
        if proc and proc.poll() is None:
            try:
                proc.kill()
            except Exception:
                pass
        if winsound:
            try:
                winsound.PlaySound(None, winsound.SND_PURGE)
            except Exception:
                pass
        if self.engine:
            try:
                self.engine.stop()
            except Exception:
                pass

    # ── İç işleyiş ───────────────────────────────────────────────────────────
    def _worker(self):
        while True:
            text, done = self._queue.get()
            self._stop_event.clear()
            self.current_text = text
            self.is_speaking = True
            try:
                if self.use_piper:
                    self._speak_piper(text)
                else:
                    self._speak_pyttsx3(text)
            except Exception as e:
                logger.error(f"TTS hatası: {e}")
            finally:
                self.is_speaking = False
                self.current_text = ""
                if done:
                    done.set()

    def _speak_piper(self, text: str):
        fd, wav_path = tempfile.mkstemp(prefix="jarvis_tts_", suffix=".wav")
        os.close(fd)
        try:
            self._current_process = subprocess.Popen(
                [str(PIPER_EXE), "--model", str(VOICE_MODEL), "--output_file", wav_path],
                stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
            )
            self._current_process.communicate(input=text.encode("utf-8"))
            self._current_process = None
            if self._stop_event.is_set() or os.path.getsize(wav_path) == 0:
                return
            with wave.open(wav_path, "rb") as w:
                duration = w.getnframes() / float(w.getframerate())
            # Asenkron çal; böylece stop() sesi gerçekten kesebilir
            winsound.PlaySound(wav_path, winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
            self._stop_event.wait(timeout=duration + 0.2)
            if self._stop_event.is_set():
                winsound.PlaySound(None, winsound.SND_PURGE)
        except Exception as e:
            logger.error(f"Piper TTS hatası: {e}. pyttsx3 deneniyor...")
            self._speak_pyttsx3(text)
        finally:
            try:
                os.remove(wav_path)
            except OSError:
                pass

    def _init_pyttsx3(self):
        try:
            import pyttsx3
            self.engine = pyttsx3.init()
            for voice in self.engine.getProperty("voices"):
                if "turkish" in voice.name.lower() or "tr" in str(voice.languages).lower():
                    self.engine.setProperty("voice", voice.id)
                    break
            else:
                logger.warning("Türkçe ses bulunamadı, varsayılan ses kullanılıyor.")
            self.engine.setProperty("rate", 165)
        except Exception as e:
            logger.error(f"pyttsx3 başlatılamadı: {e}")
            self.engine = False  # tekrar denememek için

    def _speak_pyttsx3(self, text: str):
        if self.engine is None:
            self._init_pyttsx3()
        if not self.engine:
            logger.error("Hiçbir TTS motoru kullanılamıyor.")
            return
        self.engine.say(text)
        self.engine.runAndWait()
