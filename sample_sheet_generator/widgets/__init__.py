"""
Reusable UI Widgets
===================
Standalone tkinter widget classes that can be composed into any panel.

- **AutocompleteCombobox** — Combobox with a floating filtered popup.
- **ToggleField** — Checkbox + input + description row.
- **CenteredDialog** — Base class for modal dialogs that auto-centre.
- **SMDBDownloadDialog** — Credentials & background download dialog.
- **CustomColumnDialog** — Form for defining a custom optional column.
"""

from .autocomplete_combobox import AutocompleteCombobox
from .toggle_field import ToggleField
from .dialogs import CenteredDialog, SMDBDownloadDialog, CustomColumnDialog

__all__ = [
    'AutocompleteCombobox',
    'ToggleField',
    'CenteredDialog',
    'SMDBDownloadDialog',
    'CustomColumnDialog',
]
