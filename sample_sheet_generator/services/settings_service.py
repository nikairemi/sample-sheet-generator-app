"""
Settings Service
================
Load / save application settings to a JSON file.
Pure functions — no tkinter dependencies.
"""

import json
import logging
import os

logger = logging.getLogger(__name__)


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
            data = json.load(f)
        if not isinstance(data, dict):
            logger.warning("Settings file is not a JSON object, ignoring.")
            return {}
        return data
    except (json.JSONDecodeError, PermissionError, OSError) as e:
        logger.warning("Failed to load settings: %s", e)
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
    except Exception as e:
        logger.warning("Failed to save settings: %s", e)
