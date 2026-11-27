"""
core/intents.py - Hızlı komut eşleştirme
Sık kullanılan, kalıbı belli komutları LLM'e gitmeden (milisaniyede) tanır.
Eşleşme yoksa None döner ve komut Brain'e (Ollama) gider.
"""

import re

from config import APPS

# (desen, aksiyon, params) — sıra önemli, ilk eşleşen kazanır
_RULES: list[tuple[re.Pattern, str, dict]] = [
    (r"\bkamera(yı|yi)?\s+(aç|başlat)", "camera_on", {}),
    (r"\bkamera(yı|yi)?\s+kapat", "camera_off", {}),
    (r"\b(kapatmayı|kapanmayı)\s+iptal", "cancel_shutdown", {}),
    (r"^bilgisayarı\s+kapat$", "shutdown", {}),
    (r"^(bilgisayarı\s+)?yeniden\s+başlat$", "restart", {}),
    (r"\b(sesi\s+kapat|sessize\s+al|sesi\s+sustur)\b", "volume_control", {"action": "mute"}),
    (r"\bses(i)?\s+(aç|arttır|artır|yükselt)", "volume_control", {"action": "up"}),
    (r"\bses(i)?\s+(kıs|azalt|düşür)", "volume_control", {"action": "down"}),
    (r"\b(sonraki|diğer)\s+(şarkı|parça)", "media_control", {"action": "next"}),
    (r"\b(önceki)\s+(şarkı|parça)", "media_control", {"action": "prev"}),
    (r"\b(müziği|şarkıyı)\s+(durdur|duraklat|devam\s+ettir|başlat|oynat)", "media_control", {"action": "play_pause"}),
    (r"\bgünlük\s+özet", "daily_summary", {}),
    (r"\bmasaüstünü\s+(düzenle|topla|temizle)", "organize_files", {}),
]
_RULES = [(re.compile(p), a, prm) for p, a, prm in _RULES]

_VOLUME_LEVEL = re.compile(r"\bses(i)?\s+(yüzde\s+)?(\d{1,3})\b|\bses(i)?\s+%\s*(\d{1,3})")
_OPEN_APP = re.compile(r"^(?P<app>[\w\s.\-]+?)(['’][a-zçğıöşü]+)?\s+(uygulamasını\s+)?(aç|başlat|çalıştır)$")
_CLOSE_APP = re.compile(r"^(?P<app>[\w\s.\-]+?)(['’][a-zçğıöşü]+)?\s+(uygulamasını\s+)?kapat$")


def _app_key(name: str) -> str | None:
    name = name.strip().lower()
    return name if name in APPS else None


def quick_match(text: str) -> dict | None:
    """Komutu kurallarla eşleştirir. Örn: 'sesi yüzde 40 yap' → volume_control {level: 40}."""
    t = " ".join(text.lower().strip().strip(".!?").split())
    if not t:
        return None

    m = _VOLUME_LEVEL.search(t)
    if m:
        level = int(m.group(3) or m.group(5))
        return {"action": "volume_control", "params": {"level": max(0, min(100, level))}}

    for pattern, action, params in _RULES:
        if pattern.search(t):
            return {"action": action, "params": dict(params)}

    for regex, action in ((_OPEN_APP, "open_app"), (_CLOSE_APP, "close_app")):
        m = regex.match(t)
        if m and _app_key(m.group("app")):
            return {"action": action, "params": {"app": m.group("app").strip()}}

    return None
