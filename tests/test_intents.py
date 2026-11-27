import pytest

from core.intents import quick_match


@pytest.mark.parametrize("text, action, params", [
    ("Kamerayı aç", "camera_on", {}),
    ("kamera kapat", "camera_off", {}),
    ("Sesi kıs", "volume_control", {"action": "down"}),
    ("sesi aç", "volume_control", {"action": "up"}),
    ("Sesi yüzde 40 yap", "volume_control", {"level": 40}),
    ("ses 150", "volume_control", {"level": 100}),
    ("sessize al", "volume_control", {"action": "mute"}),
    ("sonraki şarkı", "media_control", {"action": "next"}),
    ("müziği durdur", "media_control", {"action": "play_pause"}),
    ("Bilgisayarı kapat", "shutdown", {}),
    ("kapatmayı iptal et", "cancel_shutdown", {}),
    ("Spotify aç", "open_app", {"app": "spotify"}),
    ("spotify'ı kapat", "close_app", {"app": "spotify"}),
    ("günlük özet", "daily_summary", {}),
])
def test_quick_match(text, action, params):
    assert quick_match(text) == {"action": action, "params": params}


@pytest.mark.parametrize("text", [
    "merhaba nasılsın",
    "spotify'ı yeniden başlat",     # bilgisayarı yeniden başlatmamalı
    "discord aç",                   # APPS'te yok → LLM / kısayol araması
    "python'u bana açıkla",
    "",
])
def test_no_quick_match(text):
    assert quick_match(text) is None
