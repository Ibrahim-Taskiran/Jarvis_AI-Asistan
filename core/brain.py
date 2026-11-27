"""
core/brain.py - JARVIS LLM Beyin Modülü
Ollama üzerinden kullanıcı komutunu JSON aksiyona çevirir.
"""

import json
import logging

from config import SIMPLE_MODEL, COMPLEX_MODEL
from core import llm

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """Sen JARVIS adlı Türkçe bir masaüstü asistansın.
Kullanıcının komutunu analiz et ve YALNIZCA tek bir JSON nesnesi döndür:
{"action": "<aksiyon>", "params": {<parametreler>}, "confirm": false}

Sohbet, soru, selamlama, dosya oluşturma/açma, web araması ya da belirsiz komutlarda MUTLAKA:
{"action": "free_chat", "params": {}, "confirm": false}

Mevcut aksiyonlar:
- open_app        : Uygulama aç               → {"app": "spotify"}
- close_app       : Uygulama kapat            → {"app": "spotify"}
- shutdown        : Bilgisayarı kapat         → {}
- restart         : Bilgisayarı yeniden başlat → {}
- cancel_shutdown : Kapatmayı iptal et        → {}
- volume_control  : Ses ayarı                 → {"action": "up|down|mute"} veya {"level": 50}
- media_control   : Medya kontrol             → {"action": "play_pause|next|prev"}
- git_push        : Değişiklikleri gönder     → {"repo": "proje_adı", "message": "commit mesajı"}
- git_pull        : Değişiklikleri çek        → {"repo": "proje_adı"}
- git_status      : Git durumu                → {"repo": "proje_adı"}
- git_fetch       : Uzakta yeni commit var mı → {"repo": "proje_adı"}
- run_terminal    : Terminal komutu           → {"command": "komut"}
- open_browser    : Site / URL aç             → {"url": "youtube"}
- organize_files  : Masaüstünü düzenle        → {}
- summarize_file  : Dosyayı özetle            → {"path": "rapor.pdf"}
- create_readme   : README oluştur            → {"repo": "proje_adı"}
- generate_prompt : Proje için prompt üret    → {"repo": "proje_adı"}
- daily_summary   : Günlük özet               → {}
- camera_on       : Kamerayı / jest kontrolünü aç → {}
- camera_off      : Kamerayı kapat            → {}
- free_chat       : Sohbet / belirsiz         → {}

Proje adı söylenmezse "repo" boş bırak; aktif proje kullanılır.

ÖRNEKLER:
"Merhaba nasılsın" → {"action": "free_chat", "params": {}, "confirm": false}
"Spotify aç" → {"action": "open_app", "params": {"app": "spotify"}, "confirm": false}
"Sesi kıs" → {"action": "volume_control", "params": {"action": "down"}, "confirm": false}
"Sesi yüzde 30 yap" → {"action": "volume_control", "params": {"level": 30}, "confirm": false}
"Bilgisayarı kapat" → {"action": "shutdown", "params": {}, "confirm": true}
"Projeyi GitHub'a yükle" → {"action": "git_push", "params": {"repo": ""}, "confirm": false}
"Jarvis projesinde değişiklik var mı" → {"action": "git_status", "params": {"repo": "jarvis"}, "confirm": false}
"Masaüstüne kalem isimli txt dosyası oluştur" → {"action": "free_chat", "params": {}, "confirm": false}
"Youtube'u aç" → {"action": "open_browser", "params": {"url": "youtube"}, "confirm": false}
"Kamera aç" → {"action": "camera_on", "params": {}, "confirm": false}
"""

FALLBACK = {"action": "free_chat", "params": {}, "confirm": False}


class BrainError(RuntimeError):
    """LLM sağlayıcısına ulaşılamadığında fırlatılır."""


class Brain:
    """Ollama LLM bağlantısını yöneten JARVIS beyin modülü."""

    DANGEROUS_ACTIONS = {"shutdown", "restart", "force_push", "delete", "run_terminal"}
    MAX_HISTORY = 6

    def __init__(self, use_complex: bool = False):
        self.model = COMPLEX_MODEL if use_complex else SIMPLE_MODEL
        self.conversation_history: list[dict] = []
        logger.info(f"Brain başlatıldı → Model: {self.model}")

    def warm_up(self) -> bool:
        """Modeli belleğe yükler; ilk komut beklemesini ortadan kaldırır."""
        return llm.warm_up(self.model)

    def _build_messages(self, user_input: str, context: dict | None = None) -> list[dict]:
        messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        if context and context.get("active_project"):
            messages.append({"role": "system",
                             "content": f"Bağlam: aktif proje = {context['active_project']}"})
        messages += self.conversation_history
        messages.append({"role": "user", "content": user_input})
        return messages

    @staticmethod
    def _extract_json(raw_response: str) -> dict | None:
        """LLM yanıtından JSON nesnesini çıkarır (markdown bloğu da olabilir)."""
        text = raw_response.strip()
        if text.startswith("```"):
            text = "\n".join(l for l in text.split("\n") if not l.strip().startswith("```")).strip()
        try:
            data = json.loads(text)
            return data if isinstance(data, dict) else None
        except json.JSONDecodeError:
            start, end = text.find("{"), text.rfind("}") + 1
            if start != -1 and end > start:
                try:
                    data = json.loads(text[start:end])
                    return data if isinstance(data, dict) else None
                except json.JSONDecodeError:
                    pass
        logger.warning(f"JSON parse edilemedi: {text[:200]}")
        return None

    def _normalize_response(self, parsed: dict) -> dict:
        if not isinstance(parsed.get("action"), str) or not parsed["action"]:
            parsed["action"] = "free_chat"
        if not isinstance(parsed.get("params"), dict):
            parsed["params"] = {}
        parsed.setdefault("confirm", False)
        if parsed["action"] in self.DANGEROUS_ACTIONS:
            parsed["confirm"] = True
        return parsed

    def think(self, user_input: str, context: dict | None = None) -> dict:
        """
        Komutu aksiyona çevirir. Model geçersiz yanıt verirse free_chat döner.
        LLM'e ulaşılamazsa BrainError fırlatır.
        """
        try:
            raw = llm.chat(self.model, self._build_messages(user_input, context),
                           json_mode=True, temperature=0.1, max_tokens=128)
        except llm.LLMConnectionError as e:
            raise BrainError(str(e)) from e
        except llm.LLMError as e:
            logger.error(f"Brain.think() hatası: {e}")
            return dict(FALLBACK)

        parsed = self._extract_json(str(raw))
        if not parsed:
            return dict(FALLBACK)

        parsed = self._normalize_response(parsed)
        self.conversation_history += [
            {"role": "user", "content": user_input},
            {"role": "assistant", "content": json.dumps(parsed, ensure_ascii=False)},
        ]
        self.conversation_history = self.conversation_history[-self.MAX_HISTORY:]
        return parsed

    def switch_model(self, use_complex: bool):
        old = self.model
        self.model = COMPLEX_MODEL if use_complex else SIMPLE_MODEL
        logger.info(f"Model değiştirildi: {old} → {self.model}")

    def clear_history(self):
        self.conversation_history.clear()

    def get_status(self) -> dict:
        return {"model": self.model, "history_length": len(self.conversation_history),
                "simple_model": SIMPLE_MODEL, "complex_model": COMPLEX_MODEL}
