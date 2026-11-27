import pytest

from core import llm
from core.brain import Brain, BrainError


def fake_chat(content):
    return lambda *a, **kw: content


def test_extract_json_variants():
    assert Brain._extract_json('{"action": "open_app"}') == {"action": "open_app"}
    assert Brain._extract_json('```json\n{"action": "x"}\n```') == {"action": "x"}
    assert Brain._extract_json('Tabii: {"action": "y", "params": {}} tamam') == {"action": "y", "params": {}}
    assert Brain._extract_json("json yok") is None
    assert Brain._extract_json("[1, 2]") is None


def test_think_normalizes_and_forces_confirm(monkeypatch):
    monkeypatch.setattr(llm, "chat", fake_chat('{"action": "shutdown"}'))
    r = Brain().think("bilgisayarı kapat")
    assert r == {"action": "shutdown", "params": {}, "confirm": True}


def test_think_invalid_output_falls_back(monkeypatch):
    monkeypatch.setattr(llm, "chat", fake_chat("anlamadım"))
    assert Brain().think("???")["action"] == "free_chat"


def test_think_connection_error(monkeypatch):
    def boom(*a, **kw):
        raise llm.LLMConnectionError("bağlanılamadı")
    monkeypatch.setattr(llm, "chat", boom)
    with pytest.raises(BrainError):
        Brain().think("spotify aç")


def test_history_is_capped(monkeypatch):
    monkeypatch.setattr(llm, "chat", fake_chat('{"action": "free_chat"}'))
    b = Brain()
    for i in range(10):
        b.think(f"mesaj {i}")
    assert len(b.conversation_history) == Brain.MAX_HISTORY


def test_context_added_to_messages():
    msgs = Brain()._build_messages("push yap", {"active_project": "Jarvis"})
    assert any("Jarvis" in m["content"] for m in msgs if m["role"] == "system")


def test_openai_compatible_provider(monkeypatch):
    import httpx
    sent = {}

    def fake_post(url, json, headers, timeout):
        sent.update(url=url, json=json, headers=headers)
        return httpx.Response(200, json={"choices": [{"message": {"content": '{"action": "camera_on"}'}}]})

    monkeypatch.setattr(llm, "LLM_PROVIDER", "openai")
    monkeypatch.setattr(llm, "LLM_BASE_URL", "https://api.example.com/v1/")
    monkeypatch.setattr(llm, "LLM_API_KEY", "anahtar")
    monkeypatch.setattr(httpx, "post", fake_post)
    assert Brain().think("kamera aç")["action"] == "camera_on"
    assert sent["url"] == "https://api.example.com/v1/chat/completions"
    assert sent["json"]["response_format"] == {"type": "json_object"}
    assert sent["headers"]["Authorization"] == "Bearer anahtar"


def test_openai_bad_key(monkeypatch):
    import httpx
    monkeypatch.setattr(llm, "LLM_PROVIDER", "openai")
    monkeypatch.setattr(httpx, "post", lambda *a, **k: httpx.Response(401, json={}))
    with pytest.raises(llm.LLMError, match="anahtar"):
        llm.chat("m", [{"role": "user", "content": "x"}])
