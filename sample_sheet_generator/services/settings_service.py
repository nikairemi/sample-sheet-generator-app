"""
Settings Service
================
Load / save application settings to a JSON file.
Pure functions — no tkinter dependencies.
"""

import json
import os


def load_settings(path):
    """
    Load settings from a JSON file.

    Args:
        path: Absolute path to ``settings.json``.

    Returns:
        ``dict`` of settings, or empty ``dict`` if file is missing /
        corrupt.
    """
    if not os.path.exists(path):
        return {}
    try:
        with open(path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return {}


def save_settings(path, settings):
    """
    Persist *settings* dict as JSON.

    Args:
        path: Absolute path to ``settings.json``.
        settings: Dict to serialise.
    """
    try:
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(settings, f, indent=2)
    except Exception:
        pass  # Silently ignore write errors
