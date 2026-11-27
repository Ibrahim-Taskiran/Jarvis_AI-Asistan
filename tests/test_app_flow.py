"""JarvisApp komut akışı: arayüz offscreen, ses ve Ollama sahte."""

import pytest

pytest.importorskip("PyQt6")

from PyQt6.QtWidgets import QApplication

import main
from core.brain import BrainError


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def jarvis(qapp, tmp_path, monkeypatch):
    monkeypatch.setattr(main, "MemoryManager", lambda: _mem(tmp_path))
    app = main.JarvisApp(main.JarvisWindow())
    app.spoken = []
    app.tts.speak = app.spoken.append
    app.tts.speak_async = app.spoken.append
    app.calls = []
    monkeypatch.setattr(main.JarvisApp, "_system",
                        staticmethod(lambda cmd, msg: app.calls.append(cmd) or {"success": True, "message": msg}))
    return app


def _mem(tmp_path):
    from core.memory import MemoryManager
    return MemoryManager(tmp_path / "m.db")


def test_dangerous_action_needs_confirmation(jarvis):
    jarvis.process_command("bilgisayarı kapat")
    assert jarvis.calls == []
    assert "emin misin" in jarvis.spoken[-1]
    jarvis.process_command("evet")
    assert jarvis.calls == [["shutdown", "/s", "/t", "60"]]


def test_confirmation_can_be_cancelled(jarvis):
    jarvis.process_command("bilgisayarı kapat")
    jarvis.process_command("hayır")
    assert jarvis.calls == [] and jarvis.spoken[-1] == "İşlem iptal edildi."


def test_quick_rule_skips_llm(jarvis, monkeypatch):
    monkeypatch.setattr(jarvis.brain, "think", lambda *a, **k: pytest.fail("LLM çağrılmamalı"))
    jarvis.process_command("kapatmayı iptal et")
    assert jarvis.calls == [["shutdown", "/a"]]


def test_sleep_mode_only_wakes_on_wake_word(jarvis, monkeypatch):
    monkeypatch.setattr(jarvis.brain, "think", lambda *a, **k: pytest.fail("uykuda LLM çağrılmamalı"))
    jarvis.sleeping = True
    jarvis.process_command("bilgisayarı kapat", source="voice")
    assert jarvis.spoken == [] and jarvis.sleeping
    jarvis.process_command("jarvis", source="voice")
    assert not jarvis.sleeping and jarvis.spoken[-1] == "Sizi dinliyorum."


def test_ollama_down_gives_clear_message(jarvis, monkeypatch):
    def down(*a, **k):
        raise BrainError("Ollama'ya bağlanılamadı. Ollama çalışıyor mu?")
    monkeypatch.setattr(jarvis.brain, "think", down)
    jarvis.process_command("merhaba nasılsın")
    assert "Ollama" in jarvis.spoken[-1]


def test_echo_is_ignored(jarvis):
    jarvis.tts.is_speaking = True
    jarvis.tts.current_text = "Spotify açıldı."
    jarvis.on_voice("spotify açıldı")
    assert jarvis._queue.empty()
    jarvis.tts.is_speaking = False
