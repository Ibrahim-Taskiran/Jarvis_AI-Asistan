"""
core/llm.py - LLM sağlayıcı katmanı
Tüm modüller LLM'e buradan erişir. İki sağlayıcı desteklenir:

  "ollama" : Yerel Ollama (varsayılan, çevrimdışı, ücretsiz)
  "openai" : OpenAI uyumlu herhangi bir API. Örnekler:
             Groq (ücretsiz katman, çok hızlı)  → https://api.groq.com/openai/v1
             LM Studio (yerel)                  → http://localhost:1234/v1
             OpenRouter (ücretsiz modeller)     → https://openrouter.ai/api/v1
"""

import logging

from config import LLM_PROVIDER, LLM_BASE_URL, LLM_API_KEY, OLLAMA_KEEP_ALIVE

logger = logging.getLogger(__name__)


class LLMError(RuntimeError):
    """LLM isteği başarısız (model yok, anahtar geçersiz vb.)."""


class LLMConnectionError(LLMError):
    """Sağlayıcıya hiç ulaşılamadı."""


def provider_name() -> str:
    return "Ollama" if LLM_PROVIDER == "ollama" else "LLM API"


def chat(model: str, messages: list[dict], json_mode: bool = False,
         temperature: float = 0.7, max_tokens: int = 300) -> str:
    """Mesajları gönderir, modelin metin cevabını döndürür."""
    if LLM_PROVIDER == "ollama":
        return _ollama_chat(model, messages, json_mode, temperature, max_tokens)
    return _openai_chat(model, messages, json_mode, temperature, max_tokens)


def warm_up(model: str) -> bool:
    """Modeli önceden belleğe yükler (Ollama) ya da API'ye ulaşılabildiğini doğrular."""
    try:
        if LLM_PROVIDER == "ollama":
            import ollama
            ollama.generate(model=model, prompt="", keep_alive=OLLAMA_KEEP_ALIVE)
        else:
            import httpx
            r = httpx.get(f"{LLM_BASE_URL.rstrip('/')}/models", headers=_headers(), timeout=10)
            r.raise_for_status()
        logger.info(f"LLM hazır: {model} ({LLM_PROVIDER})")
        return True
    except Exception as e:
        logger.warning(f"LLM hazırlanamadı ({model}): {e}")
        return False


# ── Ollama ──────────────────────────────────────────────────────────────────
def _ollama_chat(model, messages, json_mode, temperature, max_tokens) -> str:
    import ollama
    try:
        r = ollama.chat(model=model, messages=messages, format="json" if json_mode else None,
                        keep_alive=OLLAMA_KEEP_ALIVE,
                        options={"temperature": temperature, "num_predict": max_tokens})
    except ConnectionError as e:
        raise LLMConnectionError("Ollama'ya bağlanılamadı. Ollama çalışıyor mu?") from e
    except ollama.ResponseError as e:
        if e.status_code == 404:
            raise LLMError(f"'{model}' modeli yok. Kur: ollama pull {model}") from e
        raise LLMError(str(e)) from e
    except Exception as e:
        if "connect" in str(e).lower():
            raise LLMConnectionError("Ollama'ya bağlanılamadı. Ollama çalışıyor mu?") from e
        raise LLMError(str(e)) from e
    return r["message"]["content"]


# ── OpenAI uyumlu API ───────────────────────────────────────────────────────
def _headers() -> dict:
    return {"Authorization": f"Bearer {LLM_API_KEY}"} if LLM_API_KEY else {}


def _openai_chat(model, messages, json_mode, temperature, max_tokens) -> str:
    import httpx
    payload = {"model": model, "messages": messages, "temperature": temperature, "max_tokens": max_tokens}
    if json_mode:
        payload["response_format"] = {"type": "json_object"}
    try:
        r = httpx.post(f"{LLM_BASE_URL.rstrip('/')}/chat/completions", json=payload,
                       headers=_headers(), timeout=60)
    except (httpx.ConnectError, httpx.TimeoutException) as e:
        raise LLMConnectionError("LLM API'ye bağlanılamadı. İnternet ya da LLM_BASE_URL'i kontrol et.") from e
    if r.status_code == 401:
        raise LLMError("API anahtarı geçersiz. config_local.py içindeki LLM_API_KEY'i kontrol et.")
    if r.status_code == 429:
        raise LLMError("API kullanım sınırı doldu. Biraz bekle.")
    if r.status_code >= 400:
        raise LLMError(f"LLM API hatası {r.status_code}: {r.text[:200]}")
    return r.json()["choices"][0]["message"]["content"]
