"""
modules/browser_manager.py - Tarayıcı Yöneticisi
Siteleri, URL'leri ve aramaları açar (config.BROWSER_PATH ya da sistem varsayılanı).
"""

import os
import logging
import subprocess
import webbrowser
import urllib.parse

from config import BROWSER_PATH

logger = logging.getLogger(__name__)


def open_in_browser(url: str):
    if BROWSER_PATH and os.path.exists(BROWSER_PATH):
        subprocess.Popen([BROWSER_PATH, url])
    else:
        webbrowser.open(url)


class BrowserManager:
    """Tarayıcı ve web siteleri."""

    SITE_MAP = {
        "youtube": "https://www.youtube.com",
        "github": "https://github.com",
        "okul": "https://obs.firat.edu.tr",
        "obs": "https://obs.firat.edu.tr",
        "google": "https://www.google.com",
        "gmail": "https://mail.google.com",
        "chatgpt": "https://chatgpt.com",
        "claude": "https://claude.ai",
        "whatsapp": "https://web.whatsapp.com",
        "instagram": "https://www.instagram.com",
    }
    SEARCH_URLS = {
        "google": "https://www.google.com/search?q={}",
        "youtube": "https://www.youtube.com/results?search_query={}",
        "github": "https://github.com/search?q={}",
    }

    def open_url(self, url: str) -> dict:
        try:
            url = url.strip()
            if not url.startswith(("http://", "https://")):
                url = "https://" + url
            open_in_browser(url)
            return {"success": True, "message": f"{urllib.parse.urlparse(url).netloc} açıldı."}
        except Exception as e:
            logger.error(f"URL açılırken hata: {e}")
            return {"success": False, "message": f"URL açılamadı: {e}"}

    def open_site(self, site_name: str) -> dict:
        name = site_name.lower().strip()
        if not name:
            return {"success": False, "message": "Açılacak site belirtilmedi."}
        for key, url in self.SITE_MAP.items():
            if key in name:
                return self.open_url(url)
        if "." in name and " " not in name:
            return self.open_url(name)
        return self.search(name)

    def open(self, target: str) -> dict:
        """URL ya da site adı; LLM'den gelen her biçimi kabul eder."""
        t = (target or "").strip()
        if t.startswith(("http://", "https://")) or ("." in t and " " not in t):
            return self.open_url(t)
        return self.open_site(t)

    def search(self, query: str, engine: str = "google") -> dict:
        query = query.strip()
        if not query:
            return {"success": False, "message": "Aranacak metin bulunamadı."}
        url = self.SEARCH_URLS.get(engine, self.SEARCH_URLS["google"]).format(urllib.parse.quote(query))
        try:
            open_in_browser(url)
            where = {"youtube": "YouTube", "github": "GitHub"}.get(engine, "Google")
            return {"success": True, "message": f"'{query}' için {where} araması açıldı."}
        except Exception as e:
            logger.error(f"Arama hatası: {e}")
            return {"success": False, "message": f"Arama yapılamadı: {e}"}
