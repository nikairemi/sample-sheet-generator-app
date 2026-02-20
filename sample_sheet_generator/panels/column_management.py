"""
Column Management Panel
=======================
The "Optional Sample Columns" section — lets users add/remove extra
columns (application_type, sample_by_barcode, or custom columns).
"""

import tkinter as tk
from tkinter import ttk, messagebox

from ..widgets.dialogs import CustomColumnDialog


class ColumnManagementSection(ttk.LabelFrame):
    """
    Manages the list of optional columns that appear in the samples table.

    Communicates outward via:

    * ``on_columns_changed()`` — callback fired whenever columns are
      added or removed, so the samples panel can rebuild its tree.
    """

    def __init__(self, master, data_manager, *,
                 on_columns_changed=None, **kwargs):
        super().__init__(master, text="Optional Sample Columns",
                         padding="10", **kwargs)
        self.data_manager = data_manager
        self._on_columns_changed = on_columns_changed

        self.optional_columns = []  # [{name, type, options}, ...]

        self.columnconfigure(0, weight=1)

        # --- Button row ---
        btn_frame = ttk.Frame(self)
        btn_frame.grid(row=0, column=0, sticky=tk.W)

        ttk.Button(btn_frame, text="+ Add application_type",
                   command=self.add_application_type_column).grid(
                       row=0, column=0, padx=(0, 5))
        ttk.Button(btn_frame, text="+ Add sample_by_barcode",
                   command=self.add_sample_by_barcode_column).grid(
                       row=0, column=1, padx=5)
        ttk.Button(btn_frame, text="+ Add Custom Column",
                   command=self.add_custom_column).grid(
                       row=0, column=2, padx=5)

        # --- Active columns display ---
        self._display_frame = ttk.Frame(self)
        self._display_frame.grid(row=1, column=0, sticky='we', pady=(10, 0))
        self._refresh_display()

    # ==================================================================
    # Public API
    # ==================================================================

    def add_application_type_column(self):
        """Add the built-in ``application_type`` dropdown column."""
        if self._has_column('application_type'):
            messagebox.showinfo("Column Exists",
                                "application_type column is already added.")
            return
        self.optional_columns.append({
            'name': 'application_type',
            'type': 'dropdown',
            'options': self.data_manager.application_type_options,
        })
        self._notify()

    def add_sample_by_barcode_column(self):
        """Add the built-in ``sample_by_barcode`` checkbox column."""
        if self._has_column('sample_by_barcode'):
            messagebox.showinfo("Column Exists",
                                "sample_by_barcode column is already added.")
            return
        self.optional_columns.append({
            'name': 'sample_by_barcode',
            'type': 'checkbox',
            'options': None,
        })
        self._notify()

    def add_custom_column(self):
        """Open a dialog to define a new custom column."""
        existing = {c['name'] for c in self.optional_columns}
        dlg = CustomColumnDialog(self.winfo_toplevel(), existing_names=existing)
        dlg.wait_for_close()

        if dlg.result:
            self.optional_columns.append(dlg.result)
            self._notify()

    def remove_column(self, column):
        """Remove *column* (a column-def dict) after user confirmation."""
        ok = messagebox.askyesno(
            "Confirm Removal",
            f"Remove column '{column['name']}'?\n"
            "This will clear data for this column from all samples.")
        if not ok:
            return
        self.optional_columns = [
            c for c in self.optional_columns if c['name'] != column['name']
        ]
        self._notify()

    def get_state(self):
        """Serialise column definitions for settings persistence."""
        saved = []
        for col in self.optional_columns:
            saved.append({
                'name': col['name'],
                'type': col['type'],
                'options': (col['options']
                            if isinstance(col.get('options'), list) else None),
            })
        return saved

    def set_state(self, col_defs):
        """Restore columns from a settings list without triggering a
        callback per column — a single callback fires at the end."""
        for cdef in (col_defs or []):
            name = cdef.get('name', '')
            if self._has_column(name):
                continue
            if name == 'application_type':
                self.optional_columns.append({
                    'name': 'application_type',
                    'type': 'dropdown',
                    'options': self.data_manager.application_type_options,
                })
            elif name == 'sample_by_barcode':
                self.optional_columns.append({
                    'name': 'sample_by_barcode',
                    'type': 'checkbox',
                    'options': None,
                })
            else:
                self.optional_columns.append({
                    'name': name,
                    'type': cdef.get('type', 'text'),
                    'options': cdef.get('options'),
                })
        # Single rebuild after restoring all columns
        self._notify()

    # ==================================================================
    # Internal helpers
    # ==================================================================

    def _has_column(self, name):
        return any(c['name'] == name for c in self.optional_columns)

    def _notify(self):
        """Refresh display and notify parent callback when columns change."""
        self._refresh_display()  # Update the "Active columns" label display
        self.update_idletasks()  # Force tkinter to render layout changes
        # Trigger parent callback to rebuild samples tree with new columns
        if self._on_columns_changed:
            self._on_columns_changed()

    def _refresh_display(self):
        """Rebuild the "Active columns" label list."""
        for w in self._display_frame.winfo_children():
            w.destroy()

        if not self.optional_columns:
            ttk.Label(self._display_frame,
                      text="No optional columns added",
                      foreground="gray",
                      font=('TkDefaultFont', 9, 'italic')).grid(row=0, column=0)
            return

        ttk.Label(self._display_frame, text="Active columns:",
                  font=('TkDefaultFont', 9, 'bold')).grid(
                      row=0, column=0, sticky=tk.W)

        for idx, col in enumerate(self.optional_columns):
            text = f"{col['name']} ({col['type']})"
            ttk.Label(self._display_frame, text=text).grid(
                row=idx + 1, column=0, sticky=tk.W, padx=(20, 0))
            ttk.Button(self._display_frame, text="Remove",
                       command=lambda c=col: self.remove_column(c)).grid(
                           row=idx + 1, column=1, padx=5)
