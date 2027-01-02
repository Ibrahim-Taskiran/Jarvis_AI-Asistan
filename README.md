<p align="center">
  <img src="assets/jarvis.ico" alt="JARVIS" width="110">
</p>

<h1 align="center">JARVIS — Local AI Desktop Assistant</h1>

<p align="center">
  🇬🇧 <b>English</b> · 🇹🇷 <a href="README.tr.md">Türkçe</a>
</p>

<p align="center">
  Offline, privacy-first voice assistant for Windows. Turkish speech in, actions and spoken answers out.<br>
  Faster-Whisper · Ollama (Llama 3.2 / Mistral) · Piper TTS · PyQt6 · MediaPipe
</p>

---

## Features

- **Fully local by default.** Speech recognition, LLMs and TTS run on your PC. No cloud, no API keys, no subscription.
- **Pluggable AI.** Use local Ollama, or any free OpenAI-compatible API (Groq, LM Studio, OpenRouter) with one setting.
- **Voice and text.** Talk to it, or type into the HUD window. Both go through the same command queue.
- **Fast path for common commands.** "Sesi kıs", "kamerayı aç", "Spotify aç" are matched by rules in milliseconds; the LLM is only used when needed.
- **Two-model routing.** Llama 3.2 3B turns commands into JSON actions; Mistral 7B handles chat, summaries and prompt generation.
- **Interrupt and stop.** Say "dur" / "yeter", press `Esc`, or just start a new command while JARVIS is talking. Its own voice is filtered out (echo detection).
- **Safe confirmations.** Shutdown, restart and terminal commands ask "emin misin?" first. Answer "evet" / "hayır" by voice or text. Terminal commands are shown and read out in full before you answer; any other sentence drops the pending action and runs as a new command.
- **Sleep mode.** After 10 idle minutes (configurable) JARVIS only reacts to the wake word "Jarvis".
- **Gesture control.** Webcam hand gestures for play/pause, volume, scroll and show-desktop.
- **Modules:** apps (config + Start Menu auto-discovery), system volume and media keys, Git (status / pull / fetch / push with auto commit message), web and YouTube search, file open/create/find, PDF/Word/text summaries, desktop organizer, project README and AI prompt generator, daily summary, terminal commands.
- **Small HUD.** Always-on-top, draggable, scrollable results, command history (`↑`), copy result, tray icon, single instance.

## How it works

```mermaid
graph LR
    A[Microphone] --> B[Faster-Whisper]
    T[Text input] --> Q[Command queue]
    B --> Q
    Q --> R{Rule match?}
    R -- yes --> M[Modules]
    R -- no --> L[Small model<br/>JSON action]
    L --> M
    L -- chat / unknown --> C[Large model<br/>free chat]
    M --> U[PyQt6 HUD]
    M --> S[Piper / pyttsx3 TTS]
    C --> U
    C --> S
```

## Requirements

| Item | Notes |
| :--- | :--- |
| Windows 10 / 11 | 64-bit |
| [Python 3.10 – 3.13](https://www.python.org/downloads/) | Tick **"Add python.exe to PATH"** in the installer |
| [Git](https://git-scm.com/download/win) | Optional; you can download the ZIP instead |
| [Ollama](https://ollama.com/download) | Runs the language models locally |
| Microphone | Webcam optional (gesture control) |
| ~8 GB free disk, 8 GB+ RAM | Models: ~2 GB (Llama 3.2 3B) + ~4 GB (Mistral 7B) + ~1.5 GB (Whisper) |
| NVIDIA GPU | Optional. Whisper uses CUDA when available, otherwise CPU |

## Installation

Run every command in **PowerShell** (Start menu → "PowerShell"). Do not type the `!` prefix you may see in chat tools.

**1. Install Ollama and download the models**

Install Ollama from [ollama.com/download](https://ollama.com/download). It starts automatically and shows a llama icon in the tray. Then:

```powershell
ollama pull llama3.2:3b
ollama pull mistral:7b
ollama list          # both models should be listed
```

**2. Download the project**

```powershell
cd $HOME\Documents
git clone https://github.com/Ibrahim-Taskiran/Jarvis_AI-Asistan.git
cd Jarvis_AI-Asistan
```

Without Git: on GitHub click **Code → Download ZIP**, extract it, then `cd` into the extracted folder.

**3. Create a virtual environment and install the packages**

```powershell
python -m venv venv
venv\Scripts\python -m pip install --upgrade pip
venv\Scripts\python -m pip install -r requirements.txt
```

This downloads ~1 GB of packages and takes a few minutes.

**4. Run**

```powershell
venv\Scripts\python main.py
```

On first start the Whisper speech model (~1.5 GB) downloads; the status shows "YÜKLENİYOR" until it is ready. When you hear "JARVIS hazır", speak or type a command such as `Spotify aç` or `merhaba`.
The hand-tracking model (~7 MB) downloads the first time you turn on the camera.

**5. Later runs**

Double-click `start_jarvis.bat` in the project folder (no console window), or create a desktop shortcut (see [Start with Windows](#start-with-windows-optional)).

**Update to the latest version**

```powershell
cd $HOME\Documents\Jarvis_AI-Asistan
git pull
venv\Scripts\python -m pip install -r requirements.txt
```

### Better Turkish voice (optional)

Without Piper, JARVIS uses the Windows voice through `pyttsx3`. For a natural Turkish voice:

1. Download `piper_windows_amd64.zip` from [Piper releases](https://github.com/rhasspy/piper/releases) and extract it to `piper/` (so `piper/piper.exe` exists).
2. Download `tr_TR-dfki-medium.onnx` and `tr_TR-dfki-medium.onnx.json` from [piper-voices](https://huggingface.co/rhasspy/piper-voices/tree/main/tr/tr_TR/dfki/medium) into `piper/voices/`.

### Start with Windows (optional)

```powershell
# Desktop shortcut (+ Startup folder with -Startup)
powershell -ExecutionPolicy Bypass -File scripts\setup_shortcut.ps1 -Startup

# Or: scheduled task with admin rights, no UAC prompt (run in an admin PowerShell)
powershell -ExecutionPolicy Bypass -File scripts\setup_scheduler.ps1
```

`start_jarvis.bat` starts JARVIS without a console window (`pythonw`). Logs go to `data/logs/`.

## Configuration

Defaults live in `config.py` and work out of the box. Put your personal changes in a new `config_local.py` (git-ignored); every variable there overrides `config.py`:

```python
# config_local.py
APPS = {
    "spotify": "shell:AppsFolder\\SpotifyAB.SpotifyMusic_zpdnekdrzrea0!Spotify",
    "discord": r"C:\Users\me\AppData\Local\Discord\Update.exe",
}
DEFAULT_GIT_PATH = r"D:\Projects"   # scanned 2 levels deep for git repos
WHISPER_MODEL = "small"              # faster, less accurate
WHISPER_DEVICE = "cpu"
SILENCE_THRESHOLD = 0.01             # raise in a noisy room
SLEEP_TIMEOUT_MINUTES = 0            # disable sleep mode
```

Apps not listed in `APPS` are found automatically from Start Menu and desktop shortcuts.

## AI provider

| Option | Cost | Pros | Cons |
| :--- | :--- | :--- | :--- |
| **Ollama** (default) | Free | Offline, private | Needs RAM/VRAM; small models are weaker in Turkish |
| **Groq** | Free tier | Very fast, 70B models, better Turkish, no GPU load | Needs internet + API key; commands leave your PC; rate limits |
| **LM Studio** | Free | Offline, GUI to pick models | Same hardware needs as Ollama |

Switch to Groq: create a free key at [console.groq.com](https://console.groq.com/keys), then:

```python
# config_local.py
LLM_PROVIDER = "openai"
LLM_BASE_URL = "https://api.groq.com/openai/v1"
LLM_API_KEY = "gsk_..."                      # or set env var JARVIS_LLM_API_KEY
SIMPLE_MODEL = "llama-3.1-8b-instant"        # command → JSON
COMPLEX_MODEL = "llama-3.3-70b-versatile"    # chat, summaries
```

LM Studio: start its local server, set `LLM_BASE_URL = "http://localhost:1234/v1"` and use the model names it shows.
With Ollama, multilingual models such as `qwen2.5:3b` or `gemma3:4b` usually understand Turkish better than `llama3.2:3b`.

## Example commands (Turkish)

| Say / type | What happens |
| :--- | :--- |
| Spotify aç · Discord'u kapat | Opens / closes an app |
| Sesi yüzde 40 yap · Sesi kıs · Sessize al | System volume |
| Sonraki şarkı · Müziği durdur | Media keys (works with any player) |
| YouTube'da lofi müzik ara · Python dersleri ara | Web / YouTube search |
| Youtube'u aç · obs aç | Opens a site |
| Masaüstüne notlar isimli txt dosyası oluştur | Creates a file |
| rapor.pdf dosyasını aç · rapor.pdf'i özetle | Finds, opens or summarizes a file |
| Masaüstünü düzenle | Sorts desktop files into folders (asks first) |
| Projede değişiklik var mı · Projeyi GitHub'a yükle | Git status / add + commit + push |
| Jarvis projesi için prompt üret | AI coding prompt, copied to clipboard |
| Günlük özet | Today's command count + repos with changes |
| Kamerayı aç | Starts gesture control |
| Bilgisayarı kapat → evet · Kapatmayı iptal et | Shutdown in 60 s, cancel |
| Dur · Yeter | Stops speaking |
| Merhaba, bana Python'daki decorator'ları açıkla | Free chat with Mistral |

Git commands use the project you name, or the project open in VS Code / Cursor.

## Gestures

| Gesture | Action |
| :--- | :--- |
| Open palm | Play / pause |
| Thumb up / down | Volume +5 % / −5 % (repeats while held) |
| Index finger up | Scroll up |
| Fist (hold ~0.5 s) | `Alt+F4` (closes the active window) |
| Two fists crossed | `Win+D` (show desktop) |

Press `q` in the preview window or say "kamerayı kapat" to stop.

## HUD controls

| Control | Action |
| :--- | :--- |
| Click the ring | Sleep / wake |
| `Esc` or ⏹ | Stop speaking |
| `↑` / `↓` in the input | Previous commands |
| ⚙ or right click | Sleep, copy result, clear memory, hide, quit |
| — | Hide to tray (click the tray icon to show) |

## Project structure

```
Jarvis_AI-Asistan/
├── main.py              # App: command queue, flow, UI wiring
├── config.py            # Settings (override in config_local.py)
├── core/
│   ├── brain.py         # LLM: command → JSON action
│   ├── llm.py           # Provider layer: Ollama or OpenAI-compatible API
│   ├── intents.py       # Rule-based fast path (no LLM)
│   ├── router.py        # Action → module / model
│   ├── listener.py      # Microphone + Faster-Whisper, echo/stop detection
│   ├── tts.py           # Piper / pyttsx3, queued and interruptible
│   ├── safety.py        # Confirmation for dangerous actions
│   ├── memory.py        # SQLite command history
│   └── context.py       # Active window / project detection
├── modules/             # Apps, media, git, files, browser, terminal, gestures, chat ...
├── ui/window.py         # PyQt6 HUD
├── tests/               # pytest unit tests (no mic / Ollama needed)
│   └── manual/          # Hardware checks: mic, Whisper, Ollama, camera (run by hand)
├── scripts/             # Shortcut and Task Scheduler setup
├── assets/              # Icon
└── start_jarvis.bat     # Starts JARVIS without a console window
```

## Tests

```powershell
venv\Scripts\python -m pip install -r requirements-dev.txt
venv\Scripts\python -m pytest -q
```

Unit tests mock Ollama, audio and the camera. Hardware checks live in `tests/manual/` (microphone, Whisper, Ollama, camera), for example `venv\Scripts\python -m tests.manual.check_listener_quick`.

## Troubleshooting

- **"Ollama'ya bağlanılamadı"**: start Ollama (`ollama serve` or the tray app). Rule-based commands still work without it.
- **`python` is not recognized**: reinstall Python with "Add python.exe to PATH" ticked, or use `py -3.12` instead of `python`.
- **`venv\Scripts\activate` is blocked (execution policy)**: you do not need to activate; use `venv\Scripts\python ...` as above. Or run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once.
- **"Missing expression after unary operator '!'"**: remove the `!` at the start of the command and run it inside the project folder.
- **DLL load failed (PyQt6, ctranslate2)**: install the [Microsoft Visual C++ Redistributable](https://aka.ms/vs/17/release/vc_redist.x64.exe).
- **Whisper GPU errors (cuDNN / cuBLAS)**: JARVIS falls back to CPU automatically. To use the GPU: `venv\Scripts\python -m pip install nvidia-cublas-cu12 nvidia-cudnn-cu12==9.*`
- **"'model' modeli yok"**: run `ollama pull <model>`.
- **It hears nothing / hears everything**: change `SILENCE_THRESHOLD` (or `MIC_DEVICE`) in `config_local.py`. `python -m tests.manual.check_mic_diagnostic` shows your levels.
- **Slow recognition on CPU**: use `WHISPER_MODEL = "small"` and `WHISPER_BEAM_SIZE = 1`.
- **Camera does not start**: close other apps using the webcam. The first start needs internet once to download the hand model.

## License

[MIT](LICENSE)
