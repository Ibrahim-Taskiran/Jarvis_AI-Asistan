"""
modules/free_chat.py - JARVIS Serbest Sohbet Modülü
Aksiyona dönüşmeyen komutları işler:
  1) Web / YouTube araması   ("python dersleri ara", "youtube'da lofi ara")
  2) Masaüstünde dosya oluşturma ("kalem isimli txt dosyası oluştur")
  3) Uygulama ya da dosya açma ("discord aç", "rapor.pdf dosyasını aç")
  4) Doğal sohbet (COMPLEX_MODEL, son birkaç turu hatırlar)
"""

import os
import re
import logging
import threading

from config import DESKTOP_DIR, COMPLEX_MODEL, CHAT_HISTORY_TURNS
from core import llm
from modules.app_manager import AppManager, clean_app_name
from modules.browser_manager import BrowserManager
from modules.file_manager import find_file

logger = logging.getLogger(__name__)

FREE_CHAT_SYSTEM_PROMPT = (
    "Sen JARVIS adlı Türkçe bir masaüstü asistansın. Kullanıcıyla doğal Türkçe konuş. "
    "Cevapların sesli okunacak: kısa ve öz ol (en fazla 3-4 cümle), markdown ve emoji kullanma."
)

_SEARCH_RE = re.compile(r"\b(ara|arat|search)\b")
_OPEN_RE = re.compile(r"\b(aç|açar\s+mısın|açabilir\s+misin|açsana|açın)\b")
_FILLER_RE = re.compile(r"\b(google'?da|googleda|internette|youtube'?da|youtubeda|github'?da|bana|bir|lütfen|için)\b")

_history: list[dict] = []
_history_lock = threading.Lock()
_apps = AppManager()
_browser = BrowserManager()


def clear_history():
    with _history_lock:
        _history.clear()


def is_search(text: str) -> bool:
    return bool(_SEARCH_RE.search(text.lower()))


def is_open(text: str) -> bool:
    """'aç' kelimesi var mı? ('açıkla', 'kaç', 'ağaç' eşleşmez.)"""
    return bool(_OPEN_RE.search(text.lower()))


def extract_search_query(text: str) -> tuple[str, str]:
    """('youtube'da lofi müzik ara') → ('lofi müzik', 'youtube')"""
    lower = text.lower()
    engine = "youtube" if "youtube" in lower else "github" if "github" in lower else "google"
    q = _SEARCH_RE.sub(" ", lower)
    q = _FILLER_RE.sub(" ", q)
    return " ".join(q.split()).strip("'\" .,"), engine


def _search(text: str) -> dict:
    query, engine = extract_search_query(text)
    return _browser.search(query, engine)


def extract_file_name(text: str) -> str:
    lower = text.lower()
    m = re.search(r"([\w\-]+)\s+(?:isimli|isimde|adında|adlı|isminde)\s+(?:bir\s+)?(?:txt\s+)?(?:dosya|dosyası)", lower)
    if m:
        name = m.group(1)
    else:
        skip = {"txt", "dosya", "dosyası", "bir", "masaüstüne", "masaüstünde", "masaüstüme",
                "adlı", "isimli", "adında", "isminde", "yeni"}
        parts = [p for p in lower.split("oluştur")[0].split() if p not in skip]
        name = parts[-1] if parts else "yeni_dosya"
    name = re.sub(r'[<>:"/\\|?*]', "", name) or "yeni_dosya"
    return name if "." in name else f"{name}.txt"


def _create_text_file(text: str) -> dict:
    try:
        name = extract_file_name(text)
        path = DESKTOP_DIR / name
        if path.exists():
            return {"success": False, "message": f"'{name}' masaüstünde zaten var."}
        path.write_text("", encoding="utf-8")
        return {"success": True, "message": f"'{name}' masaüstünde oluşturuldu."}
    except Exception as e:
        logger.error(f"Dosya oluşturma hatası: {e}")
        return {"success": False, "message": f"Dosya oluşturulamadı: {e}"}


def extract_open_target(text: str) -> tuple[str, bool]:
    """
    Açılacak hedefi ve dosya mı olduğunu döndürür.
    'rapor.pdf'i aç' → ('rapor.pdf', True); 'discord'u aç' → ('discord', False)
    """
    lower = text.lower().strip()
    m = re.search(r"([\w\-]+\.[a-z0-9]{1,5})\b", lower)
    if m:
        return m.group(1), True
    m = re.search(r"([\w\-]+)\s+txt\b", lower)
    if m:
        return f"{m.group(1)}.txt", True
    m = re.search(r"([\w\-]+)(?:['’][a-zçğıöşü]+)?\s+(?:dosyasını|dosyayı|dosyası|belgesini)", lower)
    if m:
        return m.group(1), True
    target = _OPEN_RE.split(lower)[0]
    for w in ("masaüstündeki", "masaüstünde", "masaüstümdeki", "bilgisayardaki"):
        target = target.replace(w, " ")
    return clean_app_name(target), False


def _open_app_or_file(text: str) -> dict:
    target, is_file = extract_open_target(text)
    if not target:
        return {"success": False, "message": "Neyi açacağımı anlayamadım."}
    if is_file and re.search(r"\.(com|org|net|io|dev|ai|edu|tr)$", target):
        return _browser.open_url(target)
    if not is_file:
        res = _apps.open_app(target)
        if res["success"]:
            return res
        if target in BrowserManager.SITE_MAP:
            return _browser.open_site(target)
    path = find_file(target)
    if path:
        try:
            os.startfile(str(path))
            return {"success": True, "message": f"'{path.name}' açıldı."}
        except Exception as e:
            return {"success": False, "message": f"Açılamadı: {e}"}
    return {"success": False, "message": f"'{target}' adlı uygulama ya da dosya bulunamadı."}


def _chat_with_llm(text: str) -> dict:
    with _history_lock:
        messages = [{"role": "system", "content": FREE_CHAT_SYSTEM_PROMPT}, *_history,
                    {"role": "user", "content": text}]
    try:
        reply = llm.chat(COMPLEX_MODEL, messages, temperature=0.7, max_tokens=300).strip()
    except llm.LLMError as e:
        logger.error(f"Free chat LLM hatası: {e}")
        return {"success": False, "message": str(e)}

    with _history_lock:
        _history.extend([{"role": "user", "content": text}, {"role": "assistant", "content": reply}])
        del _history[:-CHAT_HISTORY_TURNS * 2]
    return {"success": True, "message": reply}


def execute(text: str) -> dict:
    """Metni analiz ederek arama, dosya oluşturma, açma ya da sohbet yapar."""
    lower = text.lower().strip()
    if is_search(lower):
        return _search(text)
    if "oluştur" in lower and ("txt" in lower or "dosya" in lower):
        return _create_text_file(text)
    if is_open(lower):
        return _open_app_or_file(text)
    return _chat_with_llm(text)
