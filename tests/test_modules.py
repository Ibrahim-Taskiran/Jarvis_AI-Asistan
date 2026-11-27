from types import SimpleNamespace

from core.listener import is_echo, is_stop_command
from core.memory import MemoryManager
from modules import free_chat
from modules.app_manager import clean_app_name, match_score
from modules.file_manager import FileManager, find_file, unique_path, read_text
from modules.gesture_manager import classify, GestureDebouncer
from modules.git_manager import resolve_repo, list_repos, GitManager
from modules.media_manager import MediaManager


# ── listener yardımcıları ─────────────────────────────────────────────────────
def test_echo_detection():
    spoken = "Spotify açıldı. Başka bir isteğin var mı?"
    assert is_echo("spotify açıldı", spoken)
    assert not is_echo("sesi kıs", spoken)
    assert not is_echo("bir şey", "")


def test_stop_command():
    assert is_stop_command("Dur.") and is_stop_command("yeter jarvis")
    assert not is_stop_command("müziği durdur")
    assert not is_stop_command("bu kadar uzun bir cümlede dur kelimesi geçse de komut değil")


# ── hafıza ────────────────────────────────────────────────────────────────────
def test_memory_roundtrip(tmp_path):
    m = MemoryManager(tmp_path / "m.db")
    m.save_command("spotify aç", "open_app", {"app": "spotify"}, "ok", "kural", 0.1)
    assert m.get_last_command()["action"] == "open_app"
    assert m.get_last_opened_app() == "spotify"
    assert m.count_today() == 1
    m.clear_history()
    assert m.get_history() == []


# ── uygulama adı ──────────────────────────────────────────────────────────────
def test_clean_app_name():
    assert clean_app_name("Spotify'ı aç") == "spotify"
    assert clean_app_name("visual studio code uygulamasını aç") == "visual studio code"


def test_match_score():
    assert match_score("Discord", "discord") == 1.0
    assert match_score("Android Studio", "visual studio code") < 0.7


# ── free_chat ayrıştırma ──────────────────────────────────────────────────────
def test_open_detection_ignores_similar_words():
    assert free_chat.is_open("spotify aç")
    assert free_chat.is_open("discord'u açar mısın")
    for t in ("bana python'u açıkla", "saat kaç", "ağaç dik", "amacım ne"):
        assert not free_chat.is_open(t), t


def test_search_query_keeps_words_intact():
    q, engine = free_chat.extract_search_query("google'da araba fiyatları ara")
    assert q == "araba fiyatları" and engine == "google"
    q, engine = free_chat.extract_search_query("youtube'da lofi müzik ara")
    assert q == "lofi müzik" and engine == "youtube"
    assert not free_chat.is_search("arabamı yıka")


def test_extract_file_name():
    assert free_chat.extract_file_name("masaüstüne kalem isimli txt dosyası oluştur") == "kalem.txt"
    assert free_chat.extract_file_name("notlar dosyası oluştur") == "notlar.txt"


def test_extract_open_target():
    assert free_chat.extract_open_target("rapor.pdf'i aç") == ("rapor.pdf", True)
    assert free_chat.extract_open_target("kalem txt dosyasını aç") == ("kalem.txt", True)
    assert free_chat.extract_open_target("Discord'u aç") == ("discord", False)


# ── dosya yöneticisi ──────────────────────────────────────────────────────────
def test_find_file_and_unique(tmp_path):
    (tmp_path / "a" / "b").mkdir(parents=True)
    (tmp_path / "a" / "b" / "rapor.pdf").write_text("x")
    (tmp_path / "node_modules").mkdir()
    (tmp_path / "node_modules" / "gizli.txt").write_text("x")
    assert find_file("rapor", [tmp_path]).name == "rapor.pdf"
    assert find_file("gizli.txt", [tmp_path]) is None  # ağır klasörler atlanır
    f = tmp_path / "x.txt"
    f.write_text("1")
    assert unique_path(f).name == "x (1).txt"


def test_organize_desktop_no_overwrite(tmp_path):
    (tmp_path / "Belgeler").mkdir()
    (tmp_path / "Belgeler" / "not.txt").write_text("eski")
    (tmp_path / "not.txt").write_text("yeni")
    (tmp_path / "foto.png").write_text("img")
    (tmp_path / "kisayol.lnk").write_text("lnk")
    res = FileManager(desktop_path=tmp_path).organize_desktop()
    assert res["success"] and len(res["moved_files"]) == 2
    assert (tmp_path / "Belgeler" / "not.txt").read_text() == "eski"
    assert (tmp_path / "Belgeler" / "not (1).txt").read_text() == "yeni"
    assert (tmp_path / "Resimler" / "foto.png").exists()
    assert (tmp_path / "kisayol.lnk").exists()


def test_read_text_and_readme(tmp_path):
    (tmp_path / "a.md").write_text("merhaba", encoding="utf-8")
    assert read_text(tmp_path / "a.md") == "merhaba"
    fm = FileManager(desktop_path=tmp_path)
    assert fm.create_readme(str(tmp_path))["success"]
    assert (tmp_path / "README.md").exists()
    fm.create_readme(str(tmp_path))
    assert (tmp_path / "README_JARVIS.md").exists()  # mevcut README ezilmez


# ── medya ─────────────────────────────────────────────────────────────────────
class FakeVolume:
    def __init__(self):
        self.level, self.muted = 0.5, False

    def get(self):
        return self.level

    def set(self, v):
        self.level = v
        return True

    def change(self, d):
        self.level = round(min(1, max(0, self.level + d)), 2)
        return self.level

    def toggle_mute(self):
        self.muted = not self.muted
        return self.muted


def test_media_volume_params():
    vol = FakeVolume()
    mm = MediaManager(vol)
    assert mm.media_control("", {"level": 30})["message"] == "Ses yüzde 30 yapıldı."
    assert vol.level == 0.3
    mm.media_control("", {"direction": "up"})
    assert vol.level == 0.4
    mm.media_control("down")
    assert vol.level == 0.3
    assert mm.media_control("mute")["message"] == "Ses kapatıldı."
    assert not mm.media_control("anlamsız")["success"]


# ── jest ──────────────────────────────────────────────────────────────────────
def _p(x, y):
    return SimpleNamespace(x=x, y=y)


def _hand(open_fingers=(), thumb=False, thumb_up=True):
    """21 noktalı sahte el. Açık parmağın ucu (tip) eklemin (pip) üstünde."""
    lm = [_p(0.5, 0.5) for _ in range(21)]
    lm[2] = _p(0.45, 0.55)
    for tip, pip in ((8, 6), (12, 10), (16, 14), (20, 18)):
        lm[pip] = _p(0.5, 0.45)
        lm[tip] = _p(0.5, 0.3 if tip in open_fingers else 0.6)
    lm[3] = _p(0.3, 0.5)
    lm[4] = (_p(0.2, 0.4 if thumb_up else 0.6)) if thumb else _p(0.48, 0.52)
    return lm


def test_gesture_classification():
    assert classify([(_hand((8, 12, 16, 20), thumb=True), "Right")]) == "OPEN_PALM"
    assert classify([(_hand(), "Right")]) == "FIST"
    assert classify([(_hand((8,)), "Right")]) == "INDEX_UP"
    assert classify([(_hand(thumb=True, thumb_up=True), "Right")]) == "THUMBS_UP"
    assert classify([(_hand(thumb=True, thumb_up=False), "Right")]) == "THUMBS_DOWN"
    assert classify([]) is None


def test_debouncer_requires_stable_frames_and_release():
    d = GestureDebouncer()
    fired = [d.update("FIST", t * 0.03) for t in range(40)]
    assert fired.count("FIST") == 1            # tutulsa da bir kez tetiklenir
    assert fired.index("FIST") >= 11            # yanlış tetiklemeye karşı ~12 kare bekler
    d.update(None, 2.0)
    assert [d.update("FIST", 2.0 + t * 0.03) for t in range(15)].count("FIST") == 1


# ── git ───────────────────────────────────────────────────────────────────────
def test_resolve_repo(tmp_path):
    for name in ("Jarvis_AI-Asistan", "OtherGame"):
        (tmp_path / "Project" / name / ".git").mkdir(parents=True)
    assert {p.name for p in list_repos(tmp_path)} == {"Jarvis_AI-Asistan", "OtherGame"}
    assert resolve_repo("jarvis ai asistan", root=tmp_path).endswith("Jarvis_AI-Asistan")
    assert resolve_repo("", active_project="OtherGame", root=tmp_path).endswith("OtherGame")


def test_git_status_on_temp_repo(tmp_path):
    from git import Repo
    Repo.init(tmp_path)
    (tmp_path / "a.txt").write_text("x")
    res = GitManager(str(tmp_path)).git_status()
    assert res["success"] and res["changes"] == 1
