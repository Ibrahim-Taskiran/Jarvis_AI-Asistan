"""
modules/media_manager.py - Medya ve Ses Yöneticisi
Windows medya tuşları ile oynatmayı (Spotify, YouTube, VLC ...) ve
pycaw ile sistem sesini kontrol eder. Medya tuşları odaktaki uygulamadan bağımsız çalışır.
"""

import logging

logger = logging.getLogger(__name__)


def _press(key: str):
    import pyautogui
    pyautogui.press(key)


class SystemVolume:
    """pycaw ile sistem ses seviyesi (0.0 - 1.0). pycaw yoksa medya tuşlarına düşer."""

    def __init__(self):
        self._endpoint = None
        self._tried = False

    def _get(self):
        if self._tried:
            return self._endpoint
        self._tried = True
        try:
            from pycaw.pycaw import AudioUtilities
            speakers = AudioUtilities.GetSpeakers()
            if hasattr(speakers, "EndpointVolume"):        # pycaw >= 2024
                self._endpoint = speakers.EndpointVolume
            else:                                           # eski pycaw
                from ctypes import cast, POINTER
                from comtypes import CLSCTX_ALL
                from pycaw.pycaw import IAudioEndpointVolume
                iface = speakers.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
                self._endpoint = cast(iface, POINTER(IAudioEndpointVolume))
        except Exception as e:
            logger.warning(f"pycaw kullanılamıyor, medya tuşları kullanılacak: {e}")
        return self._endpoint

    def get(self) -> float | None:
        ep = self._get()
        try:
            return float(ep.GetMasterVolumeLevelScalar()) if ep else None
        except Exception:
            return None

    def set(self, level: float) -> bool:
        ep = self._get()
        if not ep:
            return False
        try:
            ep.SetMute(0, None)
            ep.SetMasterVolumeLevelScalar(max(0.0, min(1.0, level)), None)
            return True
        except Exception as e:
            logger.error(f"Ses ayarlanamadı: {e}")
            return False

    def change(self, delta: float) -> float | None:
        current = self.get()
        if current is None:
            _press("volumeup" if delta > 0 else "volumedown")
            return None
        self.set(current + delta)
        return self.get()

    def toggle_mute(self) -> bool | None:
        ep = self._get()
        if not ep:
            _press("volumemute")
            return None
        muted = not bool(ep.GetMute())
        ep.SetMute(int(muted), None)
        return muted


class MediaManager:
    """Oynatma ve ses kontrolü."""

    STEP = 0.10

    def __init__(self, volume: SystemVolume | None = None):
        self.volume = volume or SystemVolume()

    def _safe(self, fn, ok: str, fail: str) -> dict:
        try:
            fn()
            return {"success": True, "message": ok}
        except Exception as e:
            logger.error(f"Medya hatası: {e}")
            return {"success": False, "message": fail}

    def play_pause(self) -> dict:
        return self._safe(lambda: _press("playpause"), "Oynat/duraklat yapıldı.", "Medya işlemi başarısız oldu.")

    def next_track(self) -> dict:
        return self._safe(lambda: _press("nexttrack"), "Sonraki parçaya geçildi.", "Sonraki parçaya geçilemedi.")

    def prev_track(self) -> dict:
        return self._safe(lambda: _press("prevtrack"), "Önceki parçaya geçildi.", "Önceki parçaya geçilemedi.")

    def _volume_msg(self, level: float | None, default: str) -> dict:
        if level is None:
            return {"success": True, "message": default}
        return {"success": True, "message": f"Ses yüzde {round(level * 100)}."}

    def volume_up(self) -> dict:
        return self._volume_msg(self.volume.change(self.STEP), "Ses açıldı.")

    def volume_down(self) -> dict:
        return self._volume_msg(self.volume.change(-self.STEP), "Ses kısıldı.")

    def set_volume(self, percent: int) -> dict:
        if self.volume.set(percent / 100):
            return {"success": True, "message": f"Ses yüzde {percent} yapıldı."}
        return {"success": False, "message": "Ses seviyesi ayarlanamadı."}

    def mute(self) -> dict:
        muted = self.volume.toggle_mute()
        return {"success": True, "message": "Ses açıldı." if muted is False else "Ses kapatıldı."}

    def media_control(self, action: str = "", params: dict | None = None) -> dict:
        """
        Eylem metnine ya da parametrelere göre doğru işlemi seçer.
        params örnekleri: {"level": 40}, {"direction": "down"}, {"action": "next"}
        """
        params = params or {}
        if params.get("level") is not None:
            try:
                return self.set_volume(max(0, min(100, int(params["level"]))))
            except (TypeError, ValueError):
                pass
        a = str(action or params.get("action") or params.get("direction") or "").lower()

        if any(w in a for w in ("mute", "sessiz", "sustur")):
            return self.mute()
        if any(w in a for w in ("next", "sonraki", "geç")):
            return self.next_track()
        if any(w in a for w in ("prev", "önceki", "geri")):
            return self.prev_track()
        if any(w in a for w in ("play", "pause", "dur", "başlat", "oynat", "devam")):
            return self.play_pause()
        if any(w in a for w in ("up", "aç", "art", "yükselt")):
            return self.volume_up()
        if any(w in a for w in ("down", "kıs", "azalt", "düşür")):
            return self.volume_down()
        return {"success": False, "message": "Anlaşılmayan medya komutu."}
