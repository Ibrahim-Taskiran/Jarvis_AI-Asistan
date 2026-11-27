<p align="center">
  <img src="assets/jarvis.ico" alt="JARVIS" width="110">
</p>

<h1 align="center">JARVIS — Yerel Yapay Zekâ Masaüstü Asistanı</h1>

<p align="center">
  <a href="README.md">English</a> · <b>Türkçe</b>
</p>

<p align="center">
  Windows için çevrimdışı, gizlilik odaklı sesli asistan. Türkçe konuşursun, işi yapar ve sesli cevap verir.<br>
  Faster-Whisper · Ollama (Llama 3.2 / Mistral) · Piper TTS · PyQt6 · MediaPipe
</p>

---

## Özellikler

- **Varsayılan olarak tamamen yerel.** Ses tanıma, dil modelleri ve sesli yanıt bilgisayarında çalışır. Bulut, API anahtarı ya da abonelik yok.
- **Değiştirilebilir yapay zekâ.** Yerel Ollama ya da ücretsiz OpenAI uyumlu bir API (Groq, LM Studio, OpenRouter). Tek ayar yeter.
- **Ses ve yazı.** Konuşarak ya da pencereye yazarak komut ver. İkisi de aynı komut kuyruğuna gider.
- **Sık komutlar için hızlı yol.** "Sesi kıs", "kamerayı aç", "Spotify aç" gibi komutlar kurallarla milisaniyede tanınır. Dil modeli yalnız gerektiğinde çalışır.
- **İki modelli yönlendirme.** Küçük model (Llama 3.2 3B) komutu JSON aksiyona çevirir. Büyük model (Mistral 7B) sohbet, özet ve prompt üretir.
- **Sözünü kes.** "Dur" / "yeter" de, `Esc`'ye bas ya da JARVIS konuşurken yeni komut ver. Kendi sesini duyup komut sanmaz (yankı filtresi).
- **Güvenli onay.** Kapatma, yeniden başlatma, terminal komutu ve masaüstü düzenleme önce "emin misin?" diye sorar. Sesle ya da yazıyla "evet" / "hayır" de.
- **Uyku modu.** 10 dakika komut gelmezse (ayarlanabilir) yalnız "Jarvis" kelimesine tepki verir.
- **Jest kontrolü.** Kamerayla el hareketleri: oynat/duraklat, ses, kaydırma, masaüstünü göster.
- **Modüller:** uygulama aç/kapat (config + Başlat Menüsü'nden otomatik bulma), sistem sesi ve medya tuşları, Git (status / pull / fetch / otomatik commit mesajlı push), web ve YouTube araması, dosya aç/oluştur/bul, PDF/Word/metin özeti, masaüstü düzenleme, README ve yapay zekâ promptu üretme, günlük özet, terminal komutu.
- **Küçük HUD penceresi.** Hep üstte, sürüklenebilir, kaydırılabilir sonuç alanı, komut geçmişi (`↑`), sonucu kopyalama, sistem tepsisi simgesi, tek kopya çalışma.

## Nasıl çalışır

```mermaid
graph LR
    A[Mikrofon] --> B[Faster-Whisper]
    T[Yazılı komut] --> Q[Komut kuyruğu]
    B --> Q
    Q --> R{Kural eşleşti mi?}
    R -- evet --> M[Modüller]
    R -- hayır --> L[Küçük model<br/>JSON aksiyon]
    L --> M
    L -- sohbet / bilinmeyen --> C[Büyük model<br/>serbest sohbet]
    M --> U[PyQt6 HUD]
    M --> S[Piper / pyttsx3 ses]
    C --> U
    C --> S
```

## Gereksinimler

- Windows 10/11
- Python 3.10 – 3.13
- [Ollama](https://ollama.com/download) (ya da ücretsiz API anahtarı, bkz. [Yapay zekâ sağlayıcısı](#yapay-zekâ-sağlayıcısı))
- Mikrofon (kamera isteğe bağlı)
- NVIDIA ekran kartı isteğe bağlı. Varsa Whisper otomatik olarak CUDA kullanır, yoksa CPU.

## Kurulum

```powershell
# 1. Modeller
ollama pull llama3.2:3b
ollama pull mistral:7b

# 2. Python ortamı
git clone https://github.com/<kullanici>/Jarvis_AI-Asistan.git
cd Jarvis_AI-Asistan
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt

# 3. Çalıştır
python main.py
```

Whisper modeli (`medium` için ~1,5 GB) ilk açılışta iner. El takip modeli (~7 MB) kamerayı ilk açtığında iner.

### Daha doğal Türkçe ses (isteğe bağlı)

Piper yoksa JARVIS `pyttsx3` ile Windows sesini kullanır. Doğal Türkçe ses için:

1. [Piper sürümlerinden](https://github.com/rhasspy/piper/releases) `piper_windows_amd64.zip` indir, `piper/` klasörüne çıkar (`piper/piper.exe` olmalı).
2. [piper-voices](https://huggingface.co/rhasspy/piper-voices/tree/main/tr/tr_TR/dfki/medium) sayfasından `tr_TR-dfki-medium.onnx` ve `tr_TR-dfki-medium.onnx.json` dosyalarını `piper/voices/` içine koy.

### Windows ile başlat (isteğe bağlı)

```powershell
# Masaüstü kısayolu (-Startup ile Başlangıç klasörüne de ekler)
powershell -ExecutionPolicy Bypass -File scripts\setup_shortcut.ps1 -Startup

# Ya da: yönetici yetkili, UAC sormayan zamanlanmış görev (yönetici PowerShell'de çalıştır)
powershell -ExecutionPolicy Bypass -File scripts\setup_scheduler.ps1
```

`start_jarvis.bat` JARVIS'i konsol penceresi açmadan (`pythonw`) başlatır. Kayıtlar `data/logs/` içine yazılır.

## Ayarlar

Varsayılanlar `config.py` içindedir ve kurulumdan sonra doğrudan çalışır. Kendi ayarlarını yeni bir `config_local.py` dosyasına yaz (git'e girmez). Oradaki her değişken `config.py`'dekini ezer:

```python
# config_local.py
APPS = {
    "spotify": "shell:AppsFolder\\SpotifyAB.SpotifyMusic_zpdnekdrzrea0!Spotify",
    "discord": r"C:\Users\ben\AppData\Local\Discord\Update.exe",
}
DEFAULT_GIT_PATH = r"D:\Projeler"   # git projeleri 2 seviye derinliğe kadar taranır
WHISPER_MODEL = "small"              # daha hızlı, biraz daha az doğru
WHISPER_DEVICE = "cpu"
SILENCE_THRESHOLD = 0.01             # gürültülü ortamda artır
SLEEP_TIMEOUT_MINUTES = 0            # uyku modunu kapat
```

`APPS` içinde olmayan uygulamalar Başlat Menüsü ve masaüstü kısayollarından otomatik bulunur.

## Yapay zekâ sağlayıcısı

| Seçenek | Ücret | Artısı | Eksisi |
| :--- | :--- | :--- | :--- |
| **Ollama** (varsayılan) | Ücretsiz | Çevrimdışı, gizli | RAM/VRAM ister; küçük modellerin Türkçesi zayıf |
| **Groq** | Ücretsiz katman | Çok hızlı, 70B model, daha iyi Türkçe, GPU'yu yormaz | İnternet + API anahtarı ister; komutlar bilgisayardan çıkar; kullanım sınırı var |
| **LM Studio** | Ücretsiz | Çevrimdışı, model seçmek için arayüz | Ollama ile aynı donanım ihtiyacı |

Groq'a geçmek için [console.groq.com](https://console.groq.com/keys) adresinden ücretsiz anahtar al, sonra:

```python
# config_local.py
LLM_PROVIDER = "openai"
LLM_BASE_URL = "https://api.groq.com/openai/v1"
LLM_API_KEY = "gsk_..."                      # ya da JARVIS_LLM_API_KEY ortam değişkeni
SIMPLE_MODEL = "llama-3.1-8b-instant"        # komut → JSON
COMPLEX_MODEL = "llama-3.3-70b-versatile"    # sohbet, özet
```

LM Studio: yerel sunucusunu başlat, `LLM_BASE_URL = "http://localhost:1234/v1"` yap ve LM Studio'nun gösterdiği model adlarını yaz.
Ollama'da `qwen2.5:3b` ya da `gemma3:4b` gibi çok dilli modeller Türkçeyi genelde `llama3.2:3b`'den iyi anlar.

## Örnek komutlar

| Söyle / yaz | Ne olur |
| :--- | :--- |
| Spotify aç · Discord'u kapat | Uygulama açar / kapatır |
| Sesi yüzde 40 yap · Sesi kıs · Sessize al | Sistem sesi |
| Sonraki şarkı · Müziği durdur | Medya tuşları (her oynatıcıda çalışır) |
| YouTube'da lofi müzik ara · Python dersleri ara | Web / YouTube araması |
| Youtube'u aç · obs aç | Site açar |
| Masaüstüne notlar isimli txt dosyası oluştur | Dosya oluşturur |
| rapor.pdf dosyasını aç · rapor.pdf'i özetle | Dosyayı bulur, açar ya da özetler |
| Masaüstünü düzenle | Dosyaları türüne göre klasörlere ayırır (önce sorar) |
| Projede değişiklik var mı · Projeyi GitHub'a yükle | Git durumu / add + commit + push |
| Jarvis projesi için prompt üret | Kod asistanı promptu üretir, panoya kopyalar |
| Günlük özet | Bugünkü komut sayısı + değişiklik bekleyen projeler |
| Kamerayı aç | Jest kontrolünü başlatır |
| Bilgisayarı kapat → evet · Kapatmayı iptal et | 60 sn sonra kapatır, iptal eder |
| Dur · Yeter | Konuşmayı keser |
| Merhaba, bana Python'daki decorator'ları açıkla | Büyük modelle sohbet |

Git komutları, adını söylediğin projede ya da VS Code / Cursor'da açık olan projede çalışır.

## Jestler

| Jest | Eylem |
| :--- | :--- |
| Açık el | Oynat / duraklat |
| Başparmak yukarı / aşağı | Ses +%5 / −%5 (tuttukça tekrarlar) |
| İşaret parmağı yukarı | Yukarı kaydır |
| Yumruk (~0,5 sn tut) | `Alt+F4` (aktif pencereyi kapatır) |
| Çapraz iki yumruk | `Win+D` (masaüstünü göster) |

Durdurmak için önizleme penceresinde `q`'ya bas ya da "kamerayı kapat" de.

## Pencere kontrolleri

| Kontrol | Eylem |
| :--- | :--- |
| Halkaya tıkla | Uyku / uyandır |
| `Esc` ya da ⏹ | Konuşmayı durdur |
| Giriş kutusunda `↑` / `↓` | Önceki komutlar |
| ⚙ ya da sağ tık | Uyku, sonucu kopyala, hafızayı temizle, gizle, kapat |
| — | Tepsiye gizle (tepsi simgesine tıklayınca geri gelir) |

## Proje yapısı

```
Jarvis_AI-Asistan/
├── main.py              # Uygulama: komut kuyruğu, akış, arayüz bağlantısı
├── config.py            # Ayarlar (config_local.py ile ezilir)
├── core/
│   ├── brain.py         # LLM: komut → JSON aksiyon
│   ├── llm.py           # Sağlayıcı katmanı: Ollama ya da OpenAI uyumlu API
│   ├── intents.py       # Kural tabanlı hızlı yol (LLM'siz)
│   ├── router.py        # Aksiyon → modül / model
│   ├── listener.py      # Mikrofon + Faster-Whisper, yankı/durdurma algılama
│   ├── tts.py           # Piper / pyttsx3, sıralı ve kesilebilir
│   ├── safety.py        # Tehlikeli işlemler için onay
│   ├── memory.py        # SQLite komut geçmişi
│   └── context.py       # Aktif pencere / proje tespiti
├── modules/             # Uygulama, medya, git, dosya, tarayıcı, terminal, jest, sohbet ...
├── ui/window.py         # PyQt6 HUD penceresi
├── tests/               # pytest birim testleri (mikrofon / Ollama gerekmez)
│   └── manual/          # Donanım kontrolleri: mikrofon, kamera, Ollama (elle çalıştırılır)
├── scripts/             # Kısayol ve Görev Zamanlayıcı kurulumu
├── assets/              # Simge
├── docs/                # Teknik dokümantasyon (PDF)
└── start_jarvis.bat
```

## Testler

```powershell
pip install -r requirements-dev.txt
python -m pytest -q
```

Birim testleri Ollama'yı, sesi ve kamerayı taklit eder. Donanım kontrolleri `tests/manual/` içindedir, örnek: `python -m tests.manual.check_listener_quick`.

## Sorun giderme

- **"Ollama'ya bağlanılamadı"**: Ollama'yı başlat (`ollama serve` ya da tepsi uygulaması). Kural tabanlı komutlar Ollama olmadan da çalışır.
- **"'model' modeli yok"**: `ollama pull <model>` çalıştır.
- **Hiç duymuyor / her şeyi duyuyor**: `config_local.py` içinde `SILENCE_THRESHOLD` (ya da `MIC_DEVICE`) değerini değiştir. `python -m tests.manual.check_mic_diagnostic` ses seviyelerini gösterir.
- **CPU'da tanıma yavaş**: `WHISPER_MODEL = "small"` ve `WHISPER_BEAM_SIZE = 1` kullan.
- **Kamera açılmıyor**: kamerayı kullanan diğer uygulamaları kapat. İlk açılışta el modelini indirmek için bir kez internet gerekir.

## Lisans

MIT
