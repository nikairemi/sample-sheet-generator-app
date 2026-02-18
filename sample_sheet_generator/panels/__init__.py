"""
UI Panels
=========
Major sections of the application UI, each encapsulated in its own module.

- **GlobalSection** — [Global] metadata: application, destination, etc.
- **ColumnManagementSection** — Add/remove optional sample columns.
- **SamplesSection** — [Samples] table, input row, import/paste/export.
"""

from .global_section import GlobalSection
from .column_management import ColumnManagementSection
from .samples_section import SamplesSection

__all__ = [
    'GlobalSection',
    'ColumnManagementSection',
    'SamplesSection',
]
