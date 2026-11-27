"""
modules/app_manager.py - Uygulama Yöneticisi
Uygulamaları açar ve kapatır. config.APPS'te olmayan uygulamaları
Başlat Menüsü / Masaüstü kısayollarından bulur (liste önbelleğe alınır).
"""

import os
import re
import time
import difflib
import logging

import psutil

from config import APPS, APP_PROCESSES, APPDATA, DESKTOP_DIR

logger = logging.getLogger(__name__)

SHORTCUT_DIRS = [
    os.path.join(os.environ.get("PROGRAMDATA", r"C:\ProgramData"), r"Microsoft\Windows\Start Menu\Programs"),
    str(APPDATA / "Microsoft" / "Windows" / "Start Menu" / "Programs"),
    str(DESKTOP_DIR),
    os.path.join(os.environ.get("PUBLIC", r"C:\Users\Public"), "Desktop"),
]
_CACHE_TTL = 600  # saniye
_shortcut_cache: tuple[float, list[tuple[str, str]]] = (0.0, [])

_SUFFIXES = ["uygulamasını", "uygulaması", "programını", "programı", "başlat", "çalıştır", "aç", "kapat"]


def clean_app_name(text: str) -> str:
    """'Spotify'ı aç' → 'spotify', 'visual studio code uygulamasını aç' → 'visual studio code'."""
    t = text.lower().strip()
    t = re.sub(r"['’][a-zçğıöşü]*", "", t)          # Türkçe ekler: spotify'ı → spotify
    for s in _SUFFIXES:
        t = re.sub(rf"\b{s}\b", "", t)
    return " ".join(t.split())


def match_score(candidate: str, target: str) -> float:
    """İki ad arasındaki benzerlik (0.0 - 1.0)."""
    c, t = candidate.lower().strip(), target.lower().strip()
    if c == t:
        return 1.0
    cw, tw = set(c.split()), set(t.split())
    if tw and tw.issubset(cw):
        return 0.8 + 0.15 * len(tw) / len(cw)
    if cw and cw.issubset(tw):
        return 0.75 + 0.15 * len(cw) / len(tw)
    if t in c:
        return 0.7
    if c in t:
        return 0.65
    return difflib.SequenceMatcher(None, c, t).ratio()


def _list_shortcuts() -> list[tuple[str, str]]:
    global _shortcut_cache
    ts, items = _shortcut_cache
    if items and time.time() - ts < _CACHE_TTL:
        return items
    items = []
    for start in SHORTCUT_DIRS:
        if not os.path.isdir(start):
            continue
        for root, _, files in os.walk(start):
            for f in files:
                if f.lower().endswith((".lnk", ".url")):
                    items.append((os.path.splitext(f)[0], os.path.join(root, f)))
    _shortcut_cache = (time.time(), items)
    return items


def find_shortcut(name: str, min_score: float = 0.70) -> tuple[str, str] | None:
    """En iyi eşleşen kısayolu (ad, yol) döndürür. 0.70 eşiği yanlış uygulama açılmasını önler."""
    best, best_score = None, 0.0
    for cand, path in _list_shortcuts():
        s = match_score(cand, name)
        if s > best_score:
            best, best_score = (cand, path), s
    if best and best_score >= min_score:
        logger.info(f"Kısayol eşleşmesi: '{best[0]}' ({best_score:.2f})")
        return best
    return None


class AppManager:
    """Uygulama açma ve kapatma işlemleri."""

    def _find_app_key(self, app_name: str) -> str | None:
        name = clean_app_name(app_name)
        if not name:
            return None
        if name in APPS:
            return name
        for key in APPS:
            if name in key or key in name:
                return key
        return None

    def open_app(self, app_name: str) -> dict:
        key = self._find_app_key(app_name or "")
        if key:
            path = APPS[key]
            try:
                if path.startswith("shell:") or os.path.exists(path):
                    os.startfile(path)
                    return {"success": True, "message": f"{key} açıldı."}
                logger.warning(f"{key} yolu bulunamadı: {path}. Kısayollara bakılıyor.")
            except Exception as e:
                logger.error(f"{key} açılırken hata: {e}")

        name = clean_app_name(app_name or "")
        hit = find_shortcut(name) if name else None
        if hit:
            try:
                os.startfile(hit[1])
                return {"success": True, "message": f"{hit[0]} açıldı."}
            except Exception as e:
                logger.error(f"Kısayol açılamadı: {e}")
                return {"success": False, "message": f"{hit[0]} açılamadı."}
        return {"success": False, "message": f"Uygulama bulunamadı: {app_name}"}

    def _process_names(self, key: str | None, name: str) -> set[str]:
        names = set()
        if key:
            names.update(p.lower() for p in APP_PROCESSES.get(key, []))
            path = APPS[key]
            if not path.startswith("shell:"):
                names.add(os.path.basename(path).lower())
            names.add(f"{key}.exe")
        elif name:
            names.add(f"{name.replace(' ', '')}.exe")
        return names

    def close_app(self, app_name: str) -> dict:
        key = self._find_app_key(app_name or "")
        name = clean_app_name(app_name or "")
        targets = self._process_names(key, name)
        label = key or name
        if not targets:
            return {"success": False, "message": f"Uygulama bulunamadı: {app_name}"}

        procs = []
        for proc in psutil.process_iter(["name"]):
            try:
                if (proc.info["name"] or "").lower() in targets:
                    proc.terminate()
                    procs.append(proc)
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue
        if not procs:
            return {"success": False, "message": f"{label} çalışan işlemler arasında bulunamadı."}
        _, alive = psutil.wait_procs(procs, timeout=3)
        for p in alive:
            try:
                p.kill()
            except psutil.Error:
                pass
        logger.info(f"Uygulama kapatıldı: {label}")
        return {"success": True, "message": f"{label} kapatıldı."}
