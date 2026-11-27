"""
modules/git_manager.py - Git Yöneticisi
add/commit/push, pull, fetch ve status işlemleri. Proje adını klasör yoluna çevirir.
"""

import os
import datetime
import logging
from pathlib import Path

from git import Repo, InvalidGitRepositoryError, NoSuchPathError

from config import DEFAULT_GIT_PATH, BASE_DIR

logger = logging.getLogger(__name__)


def _norm(name: str) -> str:
    return "".join(ch for ch in name.lower() if ch.isalnum())


def list_repos(root: str | Path = DEFAULT_GIT_PATH, max_depth: int = 2) -> list[Path]:
    """Kök klasör altındaki git depolarını (en fazla max_depth seviye) listeler."""
    root = Path(root)
    found: list[Path] = []
    if not root.is_dir():
        return found

    def scan(d: Path, depth: int):
        try:
            for child in d.iterdir():
                if not child.is_dir() or child.name.startswith("."):
                    continue
                if (child / ".git").exists():
                    found.append(child)
                elif depth < max_depth:
                    scan(child, depth + 1)
        except PermissionError:
            pass

    scan(root, 1)
    return found


def resolve_repo(name: str | None, active_project: str | None = None,
                 root: str | Path = DEFAULT_GIT_PATH) -> str:
    """
    'jarvis' gibi bir proje adını depo yoluna çevirir.
    Sıra: tam yol → ad eşleşmesi → aktif editör projesi → JARVIS'in kendi klasörü.
    """
    for candidate in (name, active_project):
        if not candidate:
            continue
        if os.path.isdir(candidate):
            return candidate
        key = _norm(candidate)
        if not key:
            continue
        repos = list_repos(root)
        for r in repos:
            if _norm(r.name) == key:
                return str(r)
        for r in repos:
            if key in _norm(r.name) or _norm(r.name) in key:
                return str(r)
    return str(BASE_DIR)


class GitManager:
    """Git işlemlerini yöneten sınıf."""

    def __init__(self, repo_path: str = None):
        self.repo_path = repo_path or os.getcwd()
        self.repo = self._get_repo()

    def _get_repo(self) -> Repo | None:
        try:
            return Repo(self.repo_path, search_parent_directories=True)
        except (InvalidGitRepositoryError, NoSuchPathError):
            return None

    @property
    def name(self) -> str:
        return Path(self.repo.working_dir).name if self.repo else Path(self.repo_path).name

    def changed_files(self) -> list[str]:
        if not self.repo:
            return []
        files = {d.a_path for d in self.repo.index.diff(None)} | set(self.repo.untracked_files)
        if self.repo.head.is_valid():
            files |= {d.a_path for d in self.repo.index.diff("HEAD")}
        return sorted(files)

    def git_status(self) -> dict:
        if not self.repo:
            return {"success": False, "message": "Git deposu bulunamadı."}
        try:
            files = self.changed_files()
            if files:
                msg = f"{self.name} projesinde {len(files)} değişmiş dosya var."
                return {"success": True, "message": msg, "changes": len(files),
                        "display": msg + "\n" + "\n".join(files[:20])}
            return {"success": True, "message": f"{self.name} projesinde değişiklik yok.", "changes": 0}
        except Exception as e:
            logger.error(f"git status hatası: {e}")
            return {"success": False, "message": "Durum kontrol edilirken hata oluştu."}

    def git_push(self, commit_message: str = None, message_generator=None) -> dict:
        """
        Değişiklikleri ekler, commit eder ve gönderir.
        Mesaj yoksa message_generator(dosyalar) denenir, olmazsa zaman damgası kullanılır.
        """
        if not self.repo:
            return {"success": False, "message": "Git deposu bulunamadı."}
        try:
            files = self.changed_files()
            if files:
                self.repo.git.add(A=True)
                if not commit_message and message_generator:
                    try:
                        res = message_generator(files)
                        if res.get("success"):
                            commit_message = res["message"].strip().strip('"').splitlines()[0][:100]
                    except Exception as e:
                        logger.warning(f"Commit mesajı üretilemedi: {e}")
                if not commit_message:
                    commit_message = f"JARVIS: otomatik commit - {datetime.datetime.now():%Y-%m-%d %H:%M}"
                self.repo.index.commit(commit_message)
            else:
                branch = self.repo.active_branch
                tracking = branch.tracking_branch()
                if tracking and not list(self.repo.iter_commits(f"{tracking.name}..{branch.name}")):
                    return {"success": True, "message": "Gönderilecek yeni değişiklik yok."}

            origin = self.repo.remote(name="origin")
            branch = self.repo.active_branch
            if branch.tracking_branch():
                origin.push()
            else:
                origin.push(refspec=f"{branch.name}:{branch.name}", set_upstream=True)
            msg = f"{self.name} gönderildi."
            if files:
                msg += f" Commit: {commit_message}"
            return {"success": True, "message": msg}
        except Exception as e:
            logger.error(f"git push hatası: {e}")
            return {"success": False, "message": f"Push sırasında hata oluştu: {str(e)[:200]}"}

    def git_pull(self) -> dict:
        if not self.repo:
            return {"success": False, "message": "Git deposu bulunamadı."}
        try:
            self.repo.remote(name="origin").pull()
            return {"success": True, "message": f"{self.name} güncellendi."}
        except Exception as e:
            logger.error(f"git pull hatası: {e}")
            return {"success": False, "message": f"Pull sırasında hata oluştu: {str(e)[:200]}"}

    def git_fetch(self) -> dict:
        if not self.repo:
            return {"success": False, "message": "Git deposu bulunamadı."}
        try:
            self.repo.remote(name="origin").fetch()
            branch = self.repo.active_branch
            tracking = branch.tracking_branch()
            if not tracking:
                return {"success": True, "message": "Fetch tamamlandı. İzlenen uzak dal yok."}
            behind = len(list(self.repo.iter_commits(f"{branch.name}..{tracking.name}")))
            if behind:
                return {"success": True, "message": f"Uzakta {behind} yeni commit var. Pull yapmalısın."}
            return {"success": True, "message": "Fetch tamamlandı. Proje güncel."}
        except Exception as e:
            logger.error(f"git fetch hatası: {e}")
            return {"success": False, "message": "Fetch sırasında hata oluştu."}
