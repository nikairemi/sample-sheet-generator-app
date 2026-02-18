"""
Services Layer
==============
Pure business-logic functions with **no tkinter dependencies**.
These can be unit-tested without launching a GUI.

- **validate_sample_id** — Check a Sample_ID matches allowed characters.
- **build_sample_data** — Construct a sample dict + tree row values.
- **find_duplicates** — Detect duplicate IDs / barcodes.
- **export_sample_sheet** — Write [Global] + [Samples] CSV.
- **parse_import_csv** — Read a UG-style sample sheet CSV.
- **parse_clipboard** — Parse tab/comma-separated clipboard text.
- **load_settings / save_settings** — JSON persistence.
"""

from .sample_service import validate_sample_id, build_sample_data, find_duplicates
from .io_service import export_sample_sheet, parse_import_csv, parse_clipboard
from .settings_service import load_settings, save_settings

__all__ = [
    'validate_sample_id',
    'build_sample_data',
    'find_duplicates',
    'export_sample_sheet',
    'parse_import_csv',
    'parse_clipboard',
    'load_settings',
    'save_settings',
]
