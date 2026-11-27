"""
config.py - JARVIS ayarları.

Kişisel ayarlarını bu dosyayı değiştirmeden `config_local.py` dosyasına yaz
(git tarafından yok sayılır). Oradaki her değişken buradakini ezer.
"""

import os
from pathlib import Path

# ── Yollar ──────────────────────────────────────────────────────────────────
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
LOG_DIR = DATA_DIR / "logs"
DB_PATH = DATA_DIR / "memory.db"
ASSETS_DIR = BASE_DIR / "assets"
ICON_PATH = ASSETS_DIR / "jarvis.ico"

HOME = Path.home()
LOCALAPPDATA = Path(os.environ.get("LOCALAPPDATA", HOME / "AppData" / "Local"))
APPDATA = Path(os.environ.get("APPDATA", HOME / "AppData" / "Roaming"))


def _first_existing(*paths: Path) -> Path:
    for p in paths:
        if p.exists():
            return p
    return paths[0]


DESKTOP_DIR = _first_existing(HOME / "Desktop", HOME / "OneDrive" / "Desktop", HOME / "OneDrive" / "Masaüstü")
DOWNLOADS_DIR = HOME / "Downloads"
DOCUMENTS_DIR = _first_existing(HOME / "Documents", HOME / "OneDrive" / "Documents", HOME / "OneDrive" / "Belgeler")

# Dosya aramalarında bakılacak klasörler (öncelik sırasıyla)
SEARCH_DIRS = [DESKTOP_DIR, DOWNLOADS_DIR, DOCUMENTS_DIR]

# Git projelerinin bulunduğu kök klasör (alt klasörler 2 seviye taranır)
DEFAULT_GIT_PATH = os.environ.get("JARVIS_GIT_PATH", str(DOCUMENTS_DIR / "GitHub"))

# ── Uygulamalar ─────────────────────────────────────────────────────────────
# Anahtar: sesli komutta söylenen ad. Değer: exe yolu ya da "shell:AppsFolder\..." kimliği.
# Burada olmayan uygulamalar Başlat Menüsü kısayollarından otomatik bulunur.
APPS = {
    "spotify": "shell:AppsFolder\\SpotifyAB.SpotifyMusic_zpdnekdrzrea0!Spotify",
    "opera": str(LOCALAPPDATA / "Programs" / "Opera" / "launcher.exe"),
    "cursor": str(LOCALAPPDATA / "Programs" / "cursor" / "Cursor.exe"),
}

# Kapatma için işlem adları (exe adı yoldan farklıysa)
APP_PROCESSES = {
    "spotify": ["spotify.exe"],
    "opera": ["opera.exe"],
    "cursor": ["cursor.exe"],
}

# Aramalar ve linkler için tarayıcı ("" = sistem varsayılanı)
BROWSER_PATH = APPS["opera"] if Path(APPS["opera"]).exists() else ""

# ── Ses tanıma (faster-whisper) ─────────────────────────────────────────────
WHISPER_LANGUAGE = "tr"
WHISPER_MODEL = "medium"        # tiny | base | small | medium | large-v3
WHISPER_DEVICE = "auto"         # auto (CUDA varsa GPU) | cuda | cpu
WHISPER_BEAM_SIZE = 3           # 5 daha doğru ama daha yavaş
NOISE_REDUCTION = True          # noisereduce ile gürültü azaltma
SILENCE_THRESHOLD = 0.003       # Mikrofon hassasiyeti (RMS). Gürültülü ortamda artır.
MIC_DEVICE = None               # None = varsayılan mikrofon, ya da sounddevice cihaz numarası

# ── LLM ─────────────────────────────────────────────────────────────────────
# "ollama": yerel, çevrimdışı (varsayılan)
# "openai": OpenAI uyumlu API (Groq ücretsiz katman, LM Studio, OpenRouter ...). README'ye bak.
LLM_PROVIDER = "ollama"
LLM_BASE_URL = "https://api.groq.com/openai/v1"
LLM_API_KEY = os.environ.get("JARVIS_LLM_API_KEY", "")
SIMPLE_MODEL = "llama3.2:3b"    # Komut → JSON çevirisi
COMPLEX_MODEL = "mistral:7b"    # Sohbet, özet, prompt üretimi
OLLAMA_KEEP_ALIVE = "10m"       # Model bellekte ne kadar kalsın
CHAT_HISTORY_TURNS = 6          # Sohbette hatırlanan son tur sayısı

# ── Genel ───────────────────────────────────────────────────────────────────
SLEEP_TIMEOUT_MINUTES = 10      # Bu süre komut gelmezse uyku modu (0 = kapalı)
CONFIRM_TIMEOUT_SECONDS = 15    # Tehlikeli işlem onayı için bekleme
TERMINAL_TIMEOUT_SECONDS = 60
LOG_RETENTION_DAYS = 30
WAKE_WORDS = ["jarvis", "uyan"]
TEXT_MODE = False               # True: mikrofon yerine konsoldan metin girişi

# ── Yerel ayarlar (opsiyonel) ───────────────────────────────────────────────
try:
    from config_local import *  # noqa: F401,F403
except ImportError:
    pass
