import queue
import time

import pytest

from core import router
from core.safety import SafetyGuard, is_yes, is_no


def test_unknown_action_goes_to_free_chat():
    r = router.route("bilinmeyen")
    assert r["module"] == "free_chat" and r["model"] == "complex"


def test_known_actions():
    assert router.route("open_app")["module"] == "app_manager"
    assert router.route("open_app")["model"] == "simple"
    assert router.route("summarize_file")["model"] == "complex"
    assert router.is_known_action("camera_on")


def test_yes_no_words():
    assert is_yes("evet") and is_yes("Evet, yap")
    assert not is_yes("hayır yapma")
    assert is_no("hayır") and is_no("iptal et")
    assert not is_yes("spotify aç")
    assert is_yes("Tamam.") and is_yes("Jarvis, evet lütfen!") and is_yes("Evet, eminim")
    assert is_no("İptal.")


@pytest.mark.parametrize("text", [
    "tamam spotify aç", "sesi yüzde 40 yap", "olur mu öyle şey", "evet ama önce kaydet",
    "yeni bir klasör yap", "tamam hayır", "lütfen", "", "...",
])
def test_sentence_with_yes_word_is_not_confirmation(text):
    g = SafetyGuard(timeout=5)
    g.request("shutdown", {}, "bilgisayarı kapat")
    assert g.resolve(text)[0] == "cancelled"
    assert g.pending is None  # bekleyen işlem düşer, sonraki "evet" onu çalıştıramaz
    assert g.resolve("evet") == ("none", None)


def test_terminal_question_contains_exact_command():
    cmd = 'pip install "foo>=1.0" && del /q *.tmp'
    question = SafetyGuard().request("run_terminal", {"command": cmd}, "paketi kur")
    assert f"«{cmd}»" in question and "\n" not in question
    assert "emin misin" in question


@pytest.fixture
def jarvis(tmp_path, monkeypatch):
    """Ses, mikrofon ve LLM olmadan gerçek komut akışı; terminal komutları listeye yazılır."""
    pytest.importorskip("PyQt6")
    from PyQt6.QtWidgets import QApplication
    import main
    from core.memory import MemoryManager

    qapp = QApplication.instance() or QApplication([])
    monkeypatch.setattr(main, "MemoryManager", lambda: MemoryManager(tmp_path / "m.db"))
    app = main.JarvisApp(main.JarvisWindow())
    app.qapp = qapp
    app.spoken, app.ran = [], []
    app.tts.speak = app.tts.speak_async = app.spoken.append
    monkeypatch.setattr(app.terminal_manager, "run_command",
                        lambda cmd: app.ran.append(cmd) or {"success": True, "message": "Komut çalıştırıldı."})
    # Model "confirm": false dese bile onay istenmeli
    monkeypatch.setattr(app.brain, "think", lambda *a, **k: {
        "action": "run_terminal", "params": {"command": "echo selam"}, "confirm": False})
    return app


def test_terminal_runs_only_after_seen_and_confirmed(jarvis):
    jarvis.process_command("terminalde selam yaz")
    assert jarvis.ran == []
    assert "echo selam" in jarvis.spoken[-1]
    assert "echo selam" in jarvis.window.txt_result.toPlainText()
    jarvis.process_command("Evet.")
    assert jarvis.ran == ["echo selam"]


def test_new_command_drops_pending_terminal_command(jarvis):
    jarvis.process_command("terminalde selam yaz")
    jarvis.calls = []
    jarvis.handlers["volume_control"] = lambda p, c: jarvis.calls.append(p) or {"success": True, "message": "ok"}
    jarvis.process_command("sesi yüzde 40 yap")
    assert jarvis.calls == [{"level": 40}] and jarvis.ran == []


def test_yes_queued_before_question_is_ignored(jarvis):
    jarvis._queue = queue.Queue()  # arka plan işçisi eski kuyruğu dinler
    jarvis.enqueue("evet", "voice")
    jarvis.enqueue("spotify aç", "voice")
    jarvis.process_command("terminalde selam yaz")
    assert list(jarvis._queue.queue) == [("spotify aç", "voice")]


def test_confirm_timer_starts_after_question_is_spoken(jarvis):
    def slow_speak(text):
        jarvis.safety.pending.expires_at = 0  # uzun komut okunurken süre doldu
    jarvis.tts.speak = slow_speak
    jarvis.process_command("terminalde selam yaz")
    assert not jarvis.safety.pending.expired()


def test_pending_confirm_flow():
    g = SafetyGuard(timeout=5)
    assert g.requires_confirm("shutdown") and g.requires_confirm("run_terminal")
    assert not g.requires_confirm("open_app")
    g.request("shutdown", {}, "bilgisayarı kapat")
    state, p = g.resolve("evet")
    assert state == "confirmed" and p.action == "shutdown"
    assert g.resolve("evet") == ("none", None)  # tek kullanımlık


def test_pending_cancel_and_expire():
    g = SafetyGuard(timeout=5)
    g.request("restart", {}, "yeniden başlat")
    assert g.resolve("hayır")[0] == "cancelled"
    g = SafetyGuard(timeout=0.01)
    g.request("restart", {}, "yeniden başlat")
    time.sleep(0.05)
    assert g.resolve("evet")[0] == "expired"
