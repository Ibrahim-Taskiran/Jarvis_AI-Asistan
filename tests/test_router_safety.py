import time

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
