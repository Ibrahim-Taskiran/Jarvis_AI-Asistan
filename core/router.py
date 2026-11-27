"""
core/router.py - JARVIS Komut Yönlendirici
Aksiyonun hangi modele (simple/complex) ve hangi modüle gideceğini belirler.
"""

import logging

from config import SIMPLE_MODEL, COMPLEX_MODEL

logger = logging.getLogger(__name__)

# Modül eşlemesi. Sıra: aksiyon → (modül, karmaşık mı?)
ACTIONS: dict[str, tuple[str, bool]] = {
    "open_app":        ("app_manager", False),
    "close_app":       ("app_manager", False),
    "shutdown":        ("system_control", False),
    "restart":         ("system_control", False),
    "cancel_shutdown": ("system_control", False),
    "volume_control":  ("media_manager", False),
    "media_control":   ("media_manager", False),
    "git_push":        ("git_manager", False),
    "git_pull":        ("git_manager", False),
    "git_status":      ("git_manager", False),
    "git_fetch":       ("git_manager", False),
    "open_browser":    ("browser_manager", False),
    "camera_on":       ("gesture_manager", False),
    "camera_off":      ("gesture_manager", False),
    "run_terminal":    ("terminal_manager", False),
    "organize_files":  ("file_manager", True),
    "summarize_file":  ("file_manager", True),
    "create_readme":   ("file_manager", True),
    "generate_prompt": ("prompt_generator", True),
    "daily_summary":   ("daily_summary", True),
    "free_chat":       ("free_chat", True),
}

# Geriye dönük uyumluluk için listeler
SIMPLE_COMMANDS = [a for a, (_, c) in ACTIONS.items() if not c]
COMPLEX_COMMANDS = [a for a, (_, c) in ACTIONS.items() if c]
ACTION_MODULE_MAP = {a: m for a, (m, _) in ACTIONS.items()}


def route(action: str) -> dict:
    """
    Returns:
        {"model": "simple"|"complex", "model_name": "<ollama modeli>", "module": "<modül>"}
        Bilinmeyen aksiyonlar free_chat'e gider.
    """
    module, is_complex = ACTIONS.get(action, ("free_chat", True))
    if action not in ACTIONS:
        logger.info(f"Tanınmayan aksiyon '{action}', free_chat'e yönlendiriliyor.")
    kind = "complex" if is_complex else "simple"
    return {
        "model": kind,
        "model_name": COMPLEX_MODEL if is_complex else SIMPLE_MODEL,
        "module": module,
    }


def get_all_actions() -> dict:
    return {a: route(a) for a in ACTIONS}


def is_known_action(action: str) -> bool:
    return action in ACTIONS
