"""
core/listener.py - JARVIS Ses Dinleyici Modülü
faster-whisper + sounddevice ile mikrofondan Türkçe komut tanıma.

Performans notları:
- Mikrofon akışı bir kez açılır ve açık kalır (her komutta yeniden açılmaz).
- Konuşma algılanmazsa gürültü azaltma ve Whisper hiç çalışmaz.
- Konuşmadan önceki sessizlik atılır; Whisper yalnız gerekli kısmı işler.
"""

import re
import time
import logging
import threading
from collections import deque

import numpy as np

from config import (WHISPER_MODEL, WHISPER_LANGUAGE, WHISPER_DEVICE, WHISPER_BEAM_SIZE,
                    NOISE_REDUCTION, SILENCE_THRESHOLD, MIC_DEVICE)

logger = logging.getLogger(__name__)

SAMPLE_RATE = 16000          # Whisper 16 kHz bekler
CHANNELS = 1
SLICE_SECONDS = 0.1          # Her okuma 100 ms
WAIT_FOR_SPEECH_SECONDS = 5  # Konuşma yoksa bu sürede bir döngü başa döner
MAX_RECORD_SECONDS = 12      # Tek komut için üst sınır
END_SILENCE_SECONDS = 1.0    # Konuşmadan sonra bu kadar sessizlik = komut bitti
PRE_ROLL_SLICES = 3          # Konuşma başlamadan önceki 300 ms de alınır
MIN_AUDIO_LENGTH = 0.5

STOP_WORDS = ["dur", "yeter", "sus", "stop", "enough", "quiet"]
_STOP_RE = re.compile(r"\b(" + "|".join(STOP_WORDS) + r")\b")

INITIAL_PROMPT = ("Bu bir Türkçe sesli komut uygulamasıdır. Kullanıcı JARVIS'e komut verir: "
                  "Spotify aç, sesi kıs, GitHub'a yükle, kamerayı aç.")


def is_stop_command(text: str) -> bool:
    """Kısa durdurma komutu mu? (ör. 'dur', 'yeter jarvis')"""
    t = text.lower().strip().strip(".,?!;:")
    return len(t.split()) <= 3 and bool(_STOP_RE.search(t))


def _words(text: str) -> list[str]:
    return re.findall(r"\w+", text.lower())


def is_echo(heard: str, spoken: str, threshold: float = 0.6) -> bool:
    """
    Mikrofonun JARVIS'in kendi sesini duyup duymadığını tahmin eder.
    Duyulan kelimelerin büyük kısmı o an okunan metinde geçiyorsa yankıdır.
    """
    heard_w, spoken_w = _words(heard), set(_words(spoken))
    if not heard_w or not spoken_w:
        return False
    hits = sum(1 for w in heard_w if w in spoken_w)
    return hits / len(heard_w) >= threshold


class Listener:
    """Mikrofondan sürekli dinleyip Whisper ile metne çeviren modül."""

    def __init__(self, device: str = WHISPER_DEVICE, model_name: str = WHISPER_MODEL):
        from faster_whisper import WhisperModel

        self.sample_rate = SAMPLE_RATE
        self.channels = CHANNELS
        self.silence_threshold = SILENCE_THRESHOLD
        self._paused = False
        self._stop_event = threading.Event()
        self._listen_thread: threading.Thread | None = None
        self._stream = None

        self.device, compute_type = self._pick_device(device)
        logger.info(f"Whisper yükleniyor: {model_name} ({self.device}, {compute_type})")
        try:
            self.model = WhisperModel(model_name, device=self.device, compute_type=compute_type)
        except Exception as e:
            if self.device == "cpu":
                raise
            logger.warning(f"GPU ile yüklenemedi ({e}), CPU'ya geçiliyor.")
            self.device = "cpu"
            self.model = WhisperModel(model_name, device="cpu", compute_type="int8")
        self.model_name = model_name
        logger.info("Whisper hazır.")

    @staticmethod
    def _pick_device(device: str) -> tuple[str, str]:
        if device == "cpu":
            return "cpu", "int8"
        try:
            import ctranslate2
            if ctranslate2.get_cuda_device_count() > 0:
                return "cuda", "float16"
        except Exception:
            pass
        if device == "cuda":
            logger.warning("CUDA bulunamadı, CPU kullanılacak.")
        return "cpu", "int8"

    # ── Ses işleme ───────────────────────────────────────────────────────────
    @staticmethod
    def _highpass_filter(audio: np.ndarray, sr: int, cutoff: float = 80.0) -> np.ndarray:
        from scipy.signal import butter, sosfilt
        sos = butter(5, cutoff, btype="high", fs=sr, output="sos")
        return sosfilt(sos, audio).astype(np.float32)

    @staticmethod
    def _rms(audio: np.ndarray) -> float:
        return float(np.sqrt(np.mean(audio ** 2))) if audio.size else 0.0

    def _is_silent(self, audio: np.ndarray) -> bool:
        return self._rms(audio) < self.silence_threshold

    def _open_stream(self):
        if self._stream is None:
            import sounddevice as sd
            self._stream = sd.InputStream(samplerate=self.sample_rate, channels=self.channels,
                                          dtype="float32", blocksize=1024, device=MIC_DEVICE)
            self._stream.start()

    def _close_stream(self):
        if self._stream is not None:
            try:
                self._stream.stop()
                self._stream.close()
            except Exception:
                pass
            self._stream = None

    def _record_chunk(self) -> np.ndarray:
        """
        Konuşma başlayana kadar bekler (en fazla WAIT_FOR_SPEECH_SECONDS),
        sonra konuşma bitene kadar kaydeder. Konuşma yoksa boş dizi döner.
        """
        self._open_stream()
        slice_size = int(SLICE_SECONDS * self.sample_rate)
        pre_roll: deque = deque(maxlen=PRE_ROLL_SLICES)
        buffer: list[np.ndarray] = []
        speech = False
        silence = waited = recorded = 0.0

        while not self._stop_event.is_set() and not self._paused:
            data, _ = self._stream.read(slice_size)
            chunk = data.reshape(-1)
            loud = self._rms(chunk) >= self.silence_threshold

            if not speech:
                waited += SLICE_SECONDS
                if loud:
                    speech = True
                    buffer.extend(pre_roll)
                    buffer.append(chunk)
                elif waited >= WAIT_FOR_SPEECH_SECONDS:
                    break
                else:
                    pre_roll.append(chunk)
                continue

            buffer.append(chunk)
            recorded += SLICE_SECONDS
            silence = 0.0 if loud else silence + SLICE_SECONDS
            if silence >= END_SILENCE_SECONDS or recorded >= MAX_RECORD_SECONDS:
                break

        if not speech or not buffer:
            return np.array([], dtype=np.float32)

        audio = np.concatenate(buffer)
        if NOISE_REDUCTION:
            try:
                import noisereduce as nr
                audio = nr.reduce_noise(y=audio, sr=self.sample_rate, stationary=False, prop_decrease=0.75)
            except Exception as e:
                logger.debug(f"Gürültü azaltma atlandı: {e}")
        return self._highpass_filter(audio, sr=self.sample_rate)

    def _transcribe(self, audio: np.ndarray) -> str:
        try:
            segments, _ = self.model.transcribe(
                audio,
                language=WHISPER_LANGUAGE,
                task="transcribe",
                initial_prompt=INITIAL_PROMPT,
                vad_filter=True,
                vad_parameters=dict(min_silence_duration_ms=700, speech_pad_ms=300),
                beam_size=WHISPER_BEAM_SIZE,
                temperature=0.0,
                condition_on_previous_text=False,
            )
            text = " ".join(s.text.strip() for s in segments).strip()
            if text:
                logger.info(f"Tanınan metin: '{text}'")
            return text
        except Exception as e:
            logger.error(f"Transcribe hatası: {e}")
            return ""

    # ── Genel API ────────────────────────────────────────────────────────────
    def listen(self) -> str:
        """Bir komut dinler ve metni döndürür (konuşma yoksa boş)."""
        if self._paused:
            return ""
        audio = self._record_chunk()
        if audio.size < MIN_AUDIO_LENGTH * self.sample_rate or self._is_silent(audio):
            return ""
        return self._transcribe(audio)

    def start_listening(self, callback, on_stop_word=None):
        """
        Sürekli dinleme döngüsünü başlatır.

        Args:
            callback: Tanınan her metin için callback(text). Hızlı dönmeli (kuyruğa atmalı).
            on_stop_word: 'dur', 'yeter' gibi kısa durdurma komutunda çağrılır.
        """
        self._stop_event.clear()

        def _loop():
            while not self._stop_event.is_set():
                if self._paused:
                    self._close_stream()  # mikrofonu gerçekten bırak
                    time.sleep(0.3)
                    continue
                try:
                    text = self.listen()
                    if not text:
                        continue
                    if on_stop_word and is_stop_command(text):
                        logger.info(f"Durdurma komutu: '{text}'")
                        on_stop_word()
                        continue
                    callback(text)
                except Exception as e:
                    logger.error(f"Dinleme döngüsü hatası (yeniden denenecek): {e}")
                    self._close_stream()
                    time.sleep(1.0)
            self._close_stream()
            logger.info("Dinleme döngüsü durduruldu.")

        self._listen_thread = threading.Thread(target=_loop, name="listener", daemon=True)
        self._listen_thread.start()

    def stop_listening(self):
        self._stop_event.set()
        if self._listen_thread and self._listen_thread.is_alive():
            self._listen_thread.join(timeout=3)
        self._listen_thread = None

    def pause(self):
        """Mikrofonu kapatır (dinleme durur)."""
        self._paused = True

    def resume(self):
        self._paused = False

    @property
    def is_paused(self) -> bool:
        return self._paused

    @property
    def is_listening(self) -> bool:
        return self._listen_thread is not None and self._listen_thread.is_alive()

    def get_status(self) -> dict:
        return {"model": self.model_name, "language": WHISPER_LANGUAGE, "device": self.device,
                "sample_rate": self.sample_rate, "silence_threshold": self.silence_threshold,
                "paused": self._paused, "listening": self.is_listening}
