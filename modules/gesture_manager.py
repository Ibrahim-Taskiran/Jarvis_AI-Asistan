"""
modules/gesture_manager.py - Jest Kontrol Yöneticisi
Web kamerasından el hareketlerini (MediaPipe) algılar ve sistem komutlarını tetikler.

Jestler:
  OPEN_PALM        → Oynat / duraklat (medya tuşu)
  FIST             → Alt+F4 (aktif pencereyi kapat; yanlış tetiklenmesin diye uzun tutulmalı)
  THUMBS_UP / DOWN → Sesi %5 aç / kıs (tutuldukça tekrarlar)
  INDEX_UP         → Yukarı kaydır (tutuldukça tekrarlar)
  BOTH_FISTS_CROSS → Win+D (masaüstünü göster)

MediaPipe 0.10.30+ (Tasks API) ve eski sürümler (mp.solutions) desteklenir.
Tasks API için el modeli ilk açılışta data/models klasörüne indirilir (~7 MB).
"""

import math
import time
import logging
import threading
import urllib.request

from config import DATA_DIR
from modules.media_manager import SystemVolume

logger = logging.getLogger(__name__)

MODEL_URL = ("https://storage.googleapis.com/mediapipe-models/hand_landmarker/"
             "hand_landmarker/float16/latest/hand_landmarker.task")
MODEL_PATH = DATA_DIR / "models" / "hand_landmarker.task"

PREVIEW_WIDTH = 400
STABLE_FRAMES = {"FIST": 12, "BOTH_FISTS_CROSS": 8}   # diğerleri: DEFAULT_STABLE_FRAMES
DEFAULT_STABLE_FRAMES = 5
REPEATABLE = {"THUMBS_UP", "THUMBS_DOWN", "INDEX_UP"}
COOLDOWN = 0.8

HAND_CONNECTIONS = [(0, 1), (1, 2), (2, 3), (3, 4), (0, 5), (5, 6), (6, 7), (7, 8), (5, 9), (9, 10),
                    (10, 11), (11, 12), (9, 13), (13, 14), (14, 15), (15, 16), (13, 17), (0, 17),
                    (17, 18), (18, 19), (19, 20)]


# ── Jest sınıflandırma (saf fonksiyonlar, test edilebilir) ─────────────────────
def _finger_open(lm, tip: int, pip: int) -> bool:
    return lm[tip].y < lm[pip].y


def is_fist(lm) -> bool:
    return not any(_finger_open(lm, t, p) for t, p in ((8, 6), (12, 10), (16, 14), (20, 18)))


def classify_single(lm) -> str | None:
    """Tek elin 21 landmark noktasından jest adı çıkarır."""
    index_open = _finger_open(lm, 8, 6)
    middle_open = _finger_open(lm, 12, 10)
    ring_open = _finger_open(lm, 16, 14)
    pinky_open = _finger_open(lm, 20, 18)
    d_4_5 = math.hypot(lm[4].x - lm[5].x, lm[4].y - lm[5].y)
    d_2_5 = math.hypot(lm[2].x - lm[5].x, lm[2].y - lm[5].y)
    thumb_open = d_4_5 > d_2_5 * 1.3

    if index_open and not middle_open and not ring_open and not pinky_open and lm[8].y < lm[5].y:
        return "INDEX_UP"
    if index_open and middle_open and ring_open and pinky_open and thumb_open:
        return "OPEN_PALM"
    if not (index_open or middle_open or ring_open or pinky_open):
        if thumb_open:
            if lm[4].y < lm[3].y:
                return "THUMBS_UP"
            if lm[4].y > lm[3].y:
                return "THUMBS_DOWN"
            return None
        return "FIST"
    return None


def classify(hands: list[tuple[list, str]]) -> str | None:
    """hands: [(landmarks, 'Left'|'Right'), ...]"""
    if not hands:
        return None
    if len(hands) == 2 and all(is_fist(lm) for lm, _ in hands):
        wrist = {label: lm[0].x for lm, label in hands}
        if "Left" in wrist and "Right" in wrist and wrist["Left"] > wrist["Right"]:
            return "BOTH_FISTS_CROSS"
    return classify_single(hands[0][0])


class GestureDebouncer:
    """Jestin birkaç kare boyunca sabit kalmasını ister; titreşimli tetiklemeyi önler."""

    def __init__(self):
        self.candidate = None
        self.count = 0
        self.last_fired = None
        self.last_time = 0.0

    def update(self, gesture: str | None, now: float) -> str | None:
        if gesture != self.candidate:
            self.candidate, self.count = gesture, 0
            if gesture is None:
                self.last_fired = None   # el bırakıldı, aynı jest tekrar tetiklenebilir
        self.count += 1
        if gesture is None or self.count < STABLE_FRAMES.get(gesture, DEFAULT_STABLE_FRAMES):
            return None
        if now - self.last_time < COOLDOWN:
            return None
        if gesture == self.last_fired and gesture not in REPEATABLE:
            return None
        self.last_fired, self.last_time = gesture, now
        return gesture


# ── El algılayıcı (iki MediaPipe API'si için ortak arayüz) ─────────────────────
class _HandDetector:
    def __init__(self):
        import mediapipe as mp
        self.mp = mp
        self.legacy = hasattr(mp, "solutions")
        self._t0 = time.monotonic()
        if self.legacy:
            self.hands = mp.solutions.hands.Hands(static_image_mode=False, max_num_hands=2,
                                                  min_detection_confidence=0.7, min_tracking_confidence=0.7)
        else:
            from mediapipe.tasks import python as mp_python
            from mediapipe.tasks.python import vision
            self._ensure_model()
            opts = vision.HandLandmarkerOptions(
                base_options=mp_python.BaseOptions(model_asset_path=str(MODEL_PATH)),
                running_mode=vision.RunningMode.VIDEO, num_hands=2,
                min_hand_detection_confidence=0.7, min_hand_presence_confidence=0.7,
                min_tracking_confidence=0.7)
            self.hands = vision.HandLandmarker.create_from_options(opts)

    @staticmethod
    def _ensure_model():
        if MODEL_PATH.exists() and MODEL_PATH.stat().st_size > 0:
            return
        MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
        logger.info("El modeli indiriliyor (ilk kullanım)...")
        tmp = MODEL_PATH.with_suffix(".part")
        urllib.request.urlretrieve(MODEL_URL, tmp)
        tmp.replace(MODEL_PATH)

    def detect(self, rgb) -> list[tuple[list, str]]:
        if self.legacy:
            res = self.hands.process(rgb)
            if not res.multi_hand_landmarks:
                return []
            return [(h.landmark, c.classification[0].label)
                    for h, c in zip(res.multi_hand_landmarks, res.multi_handedness)]
        image = self.mp.Image(image_format=self.mp.ImageFormat.SRGB, data=rgb)
        ts = int((time.monotonic() - self._t0) * 1000)
        res = self.hands.detect_for_video(image, ts)
        return [(lm, hd[0].category_name) for lm, hd in zip(res.hand_landmarks, res.handedness)]

    def close(self):
        try:
            self.hands.close()
        except Exception:
            pass


class GestureManager:
    """Kamerayı ve jest algılama döngüsünü yönetir."""

    def __init__(self, on_state_change=None, show_preview: bool = True, volume: SystemVolume | None = None):
        self.on_state_change = on_state_change   # callback(bool): kamera açıldı/kapandı
        self.show_preview = show_preview
        self.volume = volume or SystemVolume()
        self.is_running = False
        self.thread: threading.Thread | None = None
        self._stop = threading.Event()

    def start(self) -> dict:
        if self.is_running:
            return {"success": True, "message": "Kamera zaten açık."}
        self._stop.clear()
        self.is_running = True
        self.thread = threading.Thread(target=self._run_safe, name="gesture", daemon=True)
        self.thread.start()
        return {"success": True, "message": "Kamera ve jest kontrolü açıldı."}

    def stop(self) -> dict:
        if not self.is_running:
            return {"success": True, "message": "Kamera zaten kapalı."}
        self._stop.set()
        if self.thread and self.thread is not threading.current_thread():
            self.thread.join(timeout=3.0)
        self.thread = None
        return {"success": True, "message": "Kamera ve jest kontrolü kapatıldı."}

    def _notify(self, active: bool):
        if self.on_state_change:
            try:
                self.on_state_change(active)
            except Exception as e:
                logger.debug(f"on_state_change hatası: {e}")

    def _run_safe(self):
        try:
            self._run_loop()
        except Exception as e:
            logger.error(f"Jest döngüsü hatası: {e}")
        finally:
            self.is_running = False
            self._notify(False)

    def _run_loop(self):
        import cv2

        cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)
        if not cap.isOpened():
            cap = cv2.VideoCapture(0)
        if not cap.isOpened():
            logger.error("Web kamerası açılamadı!")
            return
        detector = None
        try:
            detector = _HandDetector()
            self._notify(True)
            debouncer = GestureDebouncer()
            logger.info("Jest kontrolü çalışıyor.")
            while not self._stop.is_set():
                ok, frame = cap.read()
                if not ok:
                    time.sleep(0.03)
                    continue
                frame = cv2.flip(frame, 1)
                h, w = frame.shape[:2]
                frame = cv2.resize(frame, (PREVIEW_WIDTH, int(PREVIEW_WIDTH * h / w)))
                hands = detector.detect(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
                gesture = classify(hands)
                fired = debouncer.update(gesture, time.time())
                if fired:
                    self._trigger_action(fired)
                if self.show_preview:
                    self._draw(cv2, frame, hands, fired or gesture)
                    cv2.imshow("JARVIS Gesture Control", frame)
                    if cv2.waitKey(1) & 0xFF == ord("q"):
                        break
        finally:
            cap.release()
            if detector:
                detector.close()
            if self.show_preview:
                cv2.destroyAllWindows()

    @staticmethod
    def _draw(cv2, frame, hands, label):
        fh, fw = frame.shape[:2]
        for lm, _ in hands:
            pts = [(int(p.x * fw), int(p.y * fh)) for p in lm]
            for a, b in HAND_CONNECTIONS:
                cv2.line(frame, pts[a], pts[b], (255, 176, 0), 2)
            for p in pts:
                cv2.circle(frame, p, 2, (0, 255, 136), -1)
        cv2.rectangle(frame, (10, fh - 40), (230, fh - 10), (7, 9, 13), -1)
        cv2.putText(frame, label or "Bekleniyor... (q: kapat)", (15, fh - 18),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 136), 1, cv2.LINE_AA)

    def _trigger_action(self, gesture: str):
        import pyautogui
        logger.info(f"Jest: {gesture}")
        try:
            if gesture == "OPEN_PALM":
                pyautogui.press("playpause")
            elif gesture == "FIST":
                pyautogui.hotkey("alt", "f4")
            elif gesture == "THUMBS_UP":
                self.volume.change(0.05)
            elif gesture == "THUMBS_DOWN":
                self.volume.change(-0.05)
            elif gesture == "INDEX_UP":
                pyautogui.scroll(300)
            elif gesture == "BOTH_FISTS_CROSS":
                pyautogui.hotkey("win", "d")
        except Exception as e:
            logger.error(f"Jest eylemi hatası: {e}")
