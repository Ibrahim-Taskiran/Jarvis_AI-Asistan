"""
modules/file_manager.py - Dosya Yöneticisi
Masaüstü düzenleme, dosya bulma, dosya özetleme (txt/md/kod/pdf/docx), README oluşturma.
"""

import os
import time
import shutil
import datetime
import logging
from pathlib import Path

from config import DESKTOP_DIR, DOWNLOADS_DIR, SEARCH_DIRS, COMPLEX_MODEL

logger = logging.getLogger(__name__)

SKIP_DIRS = {".git", "node_modules", "venv", ".venv", "__pycache__", "Library", "obj", "bin",
             "build", "dist", ".idea", ".vs", "AppData"}
TEXT_EXTS = {".txt", ".md", ".py", ".cs", ".java", ".js", ".ts", ".json", ".csv", ".html",
             ".css", ".xml", ".yml", ".yaml", ".ini", ".log", ".c", ".cpp", ".h"}
FILE_EXTENSIONS = [".txt", ".pdf", ".docx", ".xlsx", ".pptx", ".png", ".jpg", ".jpeg", ".mp4",
                   ".mp3", ".zip", ".rar", ".py", ".html", ".csv", ".json", ".md"]
MAX_SUMMARY_CHARS = 6000


def walk_limited(root: Path, max_depth: int = 3):
    """os.walk gibi, ama derinliği sınırlar ve ağır klasörleri (node_modules, .git ...) atlar."""
    root = Path(root)
    base_depth = len(root.parts)
    for dirpath, dirs, files in os.walk(root):
        depth = len(Path(dirpath).parts) - base_depth
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not d.startswith(".")]
        if depth >= max_depth:
            dirs[:] = []
        yield dirpath, dirs, files


def find_file(name: str, search_dirs=None, max_depth: int = 3) -> Path | None:
    """
    Dosyayı adına göre bulur. Önce klasör köklerinde tam ad, sonra uzantı tahmini,
    sonra sınırlı derinlikte alt klasörler aranır.
    """
    name = name.strip().strip("'\"")
    if not name:
        return None
    p = Path(name)
    if p.is_absolute() and p.is_file():
        return p
    dirs = [Path(d) for d in (search_dirs or SEARCH_DIRS) if Path(d).is_dir()]
    has_ext = bool(Path(name).suffix)
    lname = name.lower()

    for d in dirs:
        if (d / name).is_file():
            return d / name
        if not has_ext:
            for ext in FILE_EXTENSIONS:
                if (d / f"{name}{ext}").is_file():
                    return d / f"{name}{ext}"
    for d in dirs:
        for dirpath, _, files in walk_limited(d, max_depth):
            for f in files:
                fl = f.lower()
                if fl == lname or (not has_ext and os.path.splitext(fl)[0] == lname):
                    return Path(dirpath) / f
    return None


def unique_path(target: Path) -> Path:
    """Hedef doluysa 'dosya (1).txt' biçiminde boş bir ad üretir."""
    if not target.exists():
        return target
    i = 1
    while True:
        cand = target.with_name(f"{target.stem} ({i}){target.suffix}")
        if not cand.exists():
            return cand
        i += 1


def read_text(path: Path, limit: int = MAX_SUMMARY_CHARS) -> str:
    """Dosyadan düz metin çıkarır (txt/kod, pdf: PyMuPDF, docx: python-docx)."""
    ext = path.suffix.lower()
    if ext in TEXT_EXTS:
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            return f.read(limit)
    if ext == ".pdf":
        import fitz  # PyMuPDF
        out = []
        with fitz.open(path) as doc:
            for page in doc:
                out.append(page.get_text())
                if sum(map(len, out)) >= limit:
                    break
        return "".join(out)[:limit]
    if ext == ".docx":
        import docx
        return "\n".join(p.text for p in docx.Document(str(path)).paragraphs)[:limit]
    raise ValueError(f"Desteklenmeyen dosya türü: {ext}")


class FileManager:
    """Dosya ve dizin işlemleri."""

    EXT_MAP = {
        ".pdf": "Belgeler", ".docx": "Belgeler", ".doc": "Belgeler", ".txt": "Belgeler",
        ".xlsx": "Belgeler", ".pptx": "Belgeler", ".md": "Belgeler",
        ".jpg": "Resimler", ".jpeg": "Resimler", ".png": "Resimler", ".gif": "Resimler", ".webp": "Resimler",
        ".mp4": "Videolar", ".mkv": "Videolar", ".avi": "Videolar", ".mov": "Videolar",
        ".mp3": "Müzik", ".wav": "Müzik", ".flac": "Müzik",
        ".zip": "Arşivler", ".rar": "Arşivler", ".7z": "Arşivler", ".tar": "Arşivler", ".gz": "Arşivler",
    }
    SKIP_EXTS = {".lnk", ".url", ".ini"}

    def __init__(self, desktop_path: Path | None = None, downloads_path: Path | None = None):
        self.desktop_path = Path(desktop_path or DESKTOP_DIR)
        self.downloads_path = Path(downloads_path or DOWNLOADS_DIR)

    def organize_desktop(self, dry_run: bool = False) -> dict:
        """Masaüstündeki dosyaları uzantılarına göre alt klasörlere taşır (üzerine yazmaz)."""
        if not self.desktop_path.exists():
            return {"success": False, "message": f"Masaüstü bulunamadı: {self.desktop_path}"}

        summary = {k: 0 for k in sorted(set(self.EXT_MAP.values()))} | {"Diğer": 0}
        moved, failed = [], 0
        for item in self.desktop_path.iterdir():
            if not item.is_file() or item.name.startswith(".") or item.suffix.lower() in self.SKIP_EXTS:
                continue
            folder = self.EXT_MAP.get(item.suffix.lower(), "Diğer")
            target = unique_path(self.desktop_path / folder / item.name)
            if not dry_run:
                try:
                    target.parent.mkdir(exist_ok=True)
                    shutil.move(str(item), str(target))
                except Exception as e:
                    logger.error(f"Taşınamadı {item.name}: {e}")
                    failed += 1
                    continue
            summary[folder] += 1
            moved.append(f"'{item.name}' -> {folder}/")

        total = len(moved)
        if total == 0:
            msg = "Masaüstünde düzenlenecek dosya yok."
        else:
            parts = ", ".join(f"{v} {k}" for k, v in summary.items() if v)
            msg = f"{total} dosya {'taşınacak' if dry_run else 'taşındı'}: {parts}."
        if failed:
            msg += f" {failed} dosya taşınamadı."
        return {"success": True, "message": msg, "details": summary, "moved_files": moved, "dry_run": dry_run}

    def summarize_file(self, filepath: str, use_llm: bool = True) -> dict:
        """Dosyayı bulur, metnini çıkarır ve LLM ile kısa Türkçe özet üretir."""
        path = find_file(filepath) if filepath else None
        if not path:
            return {"success": False, "message": f"Dosya bulunamadı: {filepath}"}
        try:
            stat = path.stat()
            info = (f"{path.name} · {stat.st_size / 1048576:.2f} MB · "
                    f"{datetime.datetime.fromtimestamp(stat.st_mtime):%Y-%m-%d %H:%M}")
            try:
                text = read_text(path)
            except ImportError as e:
                return {"success": False, "message": f"Bu dosya için kütüphane eksik: {e.name}. pip install yap."}
            except ValueError as e:
                return {"success": True, "message": f"{info}. {e}"}

            if not text.strip():
                return {"success": True, "message": f"{info}. Dosyada okunabilir metin yok."}
            if not use_llm:
                return {"success": True, "message": info, "display": f"{info}\n\n{text[:500]}"}

            from core import llm
            summary = llm.chat(COMPLEX_MODEL, [
                {"role": "system", "content": "Verilen metni en fazla 5 cümleyle Türkçe özetle."},
                {"role": "user", "content": text},
            ], temperature=0.3, max_tokens=300).strip()
            return {"success": True, "message": summary, "display": f"{info}\n\n{summary}"}
        except Exception as e:
            logger.error(f"Özet hatası: {e}")
            return {"success": False, "message": f"Dosya özetlenemedi: {e}"}

    def create_readme(self, project_path: str) -> dict:
        """Proje klasör yapısını içeren temel README.md oluşturur (varsa README_JARVIS.md)."""
        path = Path(project_path)
        if not path.is_dir():
            return {"success": False, "message": "Proje dizini bulunamadı."}
        readme = path / "README.md"
        if readme.exists():
            readme = path / "README_JARVIS.md"  # mevcut README'yi ezme
        try:
            items = [i for i in path.iterdir() if not i.name.startswith(".") and i.name not in SKIP_DIRS]
            folders = sorted(i.name for i in items if i.is_dir())
            files = sorted(i.name for i in items if i.is_file())
            lines = [f"# {path.name}", "", "Bu dosya JARVIS tarafından otomatik oluşturuldu.", "",
                     "## Dizin Yapısı", "", "**Klasörler:**"]
            lines += [f"- `{d}/`" for d in folders] + ["", "**Dosyalar:**"]
            lines += [f"- `{f}`" for f in files]
            lines += ["", f"*Oluşturulma: {datetime.datetime.now():%Y-%m-%d %H:%M}*", ""]
            readme.write_text("\n".join(lines), encoding="utf-8")
            return {"success": True, "message": f"{readme.name} oluşturuldu: {path.name}"}
        except Exception as e:
            return {"success": False, "message": f"README oluşturulamadı: {e}"}

    def clean_downloads(self, days: int = 30, confirm: bool = False) -> dict:
        """İndirilenler'deki eski dosyaları listeler; confirm=True ise siler."""
        if not self.downloads_path.exists():
            return {"success": False, "message": f"İndirilenler bulunamadı: {self.downloads_path}"}
        limit = time.time() - days * 86400
        old = [f for f in self.downloads_path.iterdir() if f.is_file() and f.stat().st_mtime < limit]
        if not old:
            return {"success": True, "message": f"{days} günden eski dosya yok."}
        if not confirm:
            return {"success": True, "message": f"{days} günden eski {len(old)} dosya var. Silmek için onay gerekli."}
        deleted = 0
        for f in old:
            try:
                f.unlink()
                deleted += 1
            except Exception as e:
                logger.error(f"Silinemedi {f.name}: {e}")
        return {"success": True, "message": f"{deleted} eski dosya silindi."}
