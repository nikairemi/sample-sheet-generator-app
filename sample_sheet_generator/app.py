"""
Sample Sheet Generator Application
===================================
Main GUI application for generating Ultima UG100 sample sheets.

This module is a thin **compositor** — it creates the data layer and the
three main UI panels (Global, Column Management, Samples), wires them
together via callbacks, and delegates business logic to the services
layer.

Author: Nika Iremadze
Date: February 15, 2026
"""

import logging
import os
import platform
import subprocess
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from .constants import (
    APP_TITLE, APP_GEOMETRY, APP_VERSION,
    SETTINGS_FILENAME, LOG_FORMAT,
    COL_APP_TYPE, COL_SAMPLE_BY_BARCODE,
)
from .data_manager import DataManager
from .panels.global_section import GlobalSection
from .panels.column_management import ColumnManagementSection
from .panels.samples_section import SamplesSection
from .services.io_service import export_sample_sheet
from .services.sample_service import find_duplicates
from .services import settings_service

# Configure logging once at startup
logging.basicConfig(
    level=logging.INFO,
    format=LOG_FORMAT,
    handlers=[
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger(__name__)


class SampleSheetGenerator:
    """
    Main GUI application for generating Ultima UG100 sample sheets.

    Acts as the top-level compositor that owns the panels, wires their
    callbacks, and handles cross-panel concerns (export, settings, config
    folder).
    """

    def __init__(self, root):
        self.root = root
        self.root.title(APP_TITLE)
        self.root.geometry(APP_GEOMETRY)

        logger.info("Application starting — v%s", APP_VERSION)

        # Data layer: handles config and barcode/application data
        self.data_manager = DataManager()

        # Build menu bar and main UI panels
        self._build_menu_bar()
        self._build_ui()

        # Load persisted settings (toggles, columns, etc.)
        self._load_settings()

        # Save settings on window close
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    # ==================================================================
    # Menu bar
    # ==================================================================

    def _build_menu_bar(self):
        """Create a menu bar with File, Edit, and Help menus."""
        menubar = tk.Menu(self.root)
        self.root.config(menu=menubar)

        # --- File menu ---
        file_menu = tk.Menu(menubar, tearoff=0)
        file_menu.add_command(
            label="Import Sample Sheet...",
            command=lambda: self.samples_section.import_samples_csv(),
        )
        file_menu.add_command(
            label="Export Sample Sheet...", command=self._export,
        )
        file_menu.add_separator()
        file_menu.add_command(
            label="Open Config Folder", command=self._open_config_folder,
        )
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self._on_close)
        menubar.add_cascade(label="File", menu=file_menu)

        # --- Edit menu ---
        edit_menu = tk.Menu(menubar, tearoff=0)
        edit_menu.add_command(
            label="Undo        Ctrl+Z",
            command=lambda: self.samples_section._on_undo(),
        )
        edit_menu.add_command(
            label="Redo        Ctrl+Y",
            command=lambda: self.samples_section._on_redo(),
        )
        edit_menu.add_separator()
        edit_menu.add_command(
            label="Paste Samples   Ctrl+V",
            command=lambda: self.samples_section.paste_samples(None),
        )
        menubar.add_cascade(label="Edit", menu=edit_menu)

        # --- Help menu ---
        help_menu = tk.Menu(menubar, tearoff=0)
        help_menu.add_command(label="About", command=self._show_about)
        menubar.add_cascade(label="Help", menu=help_menu)

    def _show_about(self):
        """Show application version and shortcut reference."""
        messagebox.showinfo("About", (
            f"Ultima UG100 Sample Sheet Generator v{APP_VERSION}\n\n"
            "Keyboard Shortcuts:\n"
            "  Ctrl+Z  —  Undo\n"
            "  Ctrl+Y  —  Redo\n"
            "  Ctrl+V  —  Paste samples from clipboard\n"
            "  Double-click  —  Inline edit cell\n"
            "  Tab  —  Move to next cell while editing\n\n"
            "Author: Nika Iremadze"
        ))

    # ==================================================================
    # UI construction
    # ==================================================================

    def _build_ui(self):
        """Create the main layout: Global → Columns → Samples → Buttons."""
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky='nsew')

        # Allow the window and main frame to stretch with resizing
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(0, weight=1)
        main_frame.rowconfigure(2, weight=1)  # Samples section gets extra space

        # --- [Global] section ---
        self.global_section = GlobalSection(
            main_frame, self.data_manager,
            on_application_change=self._on_application_change,
        )
        self.global_section.grid(row=0, column=0, sticky='we', pady=(0, 10))

        # --- Optional columns section ---
        self.column_section = ColumnManagementSection(
            main_frame, self.data_manager,
            on_columns_changed=self._on_columns_changed,
        )
        self.column_section.grid(row=1, column=0, sticky='we', pady=(0, 10))

        # --- [Samples] section ---
        self.samples_section = SamplesSection(
            main_frame, self.data_manager,
            get_optional_columns=lambda: self.column_section.optional_columns,
            get_current_application=self.global_section.get_current_application,
            on_global_import=self._on_global_import,
            on_columns_detected=self._on_columns_detected,
        )
        self.samples_section.grid(row=2, column=0, sticky='nsew', pady=(0, 10))
        self.samples_section.bind_root(self.root)

        # --- Action buttons ---
        btn_frame = ttk.Frame(main_frame)
        btn_frame.grid(row=3, column=0, sticky='ew')

        ttk.Button(btn_frame, text="Export Sample Sheet",
                   command=self._export).pack(side=tk.RIGHT, padx=5)
        # Removed Manage Config Files button

    # ==================================================================
    # Inter-panel callbacks
    # ==================================================================

    def _on_application_change(self, app_name):
        """Global application changed → update samples input."""
        self.samples_section.update_application_type(app_name)

    def _on_columns_changed(self):
        """Column list changed → rebuild samples tree + inputs."""
        self.samples_section.rebuild()

    def _on_global_import(self, global_data):
        """CSV import contained [Global] data → apply to global panel."""
        self.global_section.set_global_data(global_data)

    def _on_columns_detected(self, new_cols):
        """CSV import found unknown optional columns → auto-add them."""
        for col_name in new_cols:
            if self.column_section._has_column(col_name):
                continue
            if col_name == COL_APP_TYPE:
                self.column_section.optional_columns.append({
                    'name': COL_APP_TYPE,
                    'type': 'dropdown',
                    'options': self.data_manager.application_type_options,
                })
            elif col_name == COL_SAMPLE_BY_BARCODE:
                self.column_section.optional_columns.append({
                    'name': COL_SAMPLE_BY_BARCODE,
                    'type': 'checkbox',
                    'options': None,
                })
            else:
                self.column_section.optional_columns.append({
                    'name': col_name,
                    'type': 'text',
                    'options': None,
                })
        # Single refresh: update active-columns display + rebuild samples tree
        self.column_section._notify()

    # ==================================================================
    # Export
    # ==================================================================

    def _export(self):
        """Validate samples, check for duplicates, and export to CSV."""
        samples = self.samples_section.samples
        if not samples:
            messagebox.showwarning("No Samples",
                                   "Please add at least one sample before exporting.")
            return

        logger.info("Export requested — %d samples", len(samples))

        # Block export if any Sample_IDs or Barcodes are duplicated
        dup_info = find_duplicates(samples)
        if dup_info['sample_id_duplicates'] or dup_info['barcode_duplicates']:
            msg = "Cannot export: Duplicates detected!\n\n"
            if dup_info['sample_id_duplicates']:
                msg += "Duplicate Sample_IDs:\n"
                for sid in dup_info['sample_id_duplicates']:
                    msg += f"  - {sid}\n"
            if dup_info['barcode_duplicates']:
                msg += "\nDuplicate Barcodes:\n"
                for bc in dup_info['barcode_duplicates']:
                    msg += f"  - {bc}\n"
            msg += "\nPlease fix duplicates before exporting."
            messagebox.showerror("Export Error", msg)
            return

        filename = filedialog.asksaveasfilename(
            title="Save Sample Sheet",
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
        )
        if not filename:
            return

        try:
            export_sample_sheet(
                filename,
                global_data=self.global_section.get_global_data(),
                samples=samples,
                optional_columns=self.column_section.optional_columns,
                application_types=self.data_manager.application_types,
            )
            logger.info("Exported %d samples to %s", len(samples), filename)
            messagebox.showinfo("Export Complete",
                                f"Sample sheet saved to:\n{filename}")
        except Exception as e:
            logger.error("Export failed: %s", e)
            messagebox.showerror("Export Error",
                                 f"Error exporting sample sheet: {str(e)}")

    # ==================================================================
    # Config folder
    # ==================================================================

    def _open_config_folder(self):
        """Open the config/ folder in the OS file explorer."""
        config_path = os.path.abspath(self.data_manager.config_dir)
        if not os.path.exists(config_path):
            try:
                os.makedirs(config_path)
            except Exception as e:
                messagebox.showerror("Error",
                                     f"Could not create config folder:\n{e}")
                return
        try:
            system = platform.system()
            if system == "Windows":
                os.startfile(config_path)
            elif system == "Darwin":
                subprocess.run(["open", config_path])
            else:
                subprocess.run(["xdg-open", config_path])
        except Exception as e:
            messagebox.showinfo(
                "Config Location",
                f"Config folder location:\n{config_path}\n\n"
                f"Could not open automatically: {e}")

    # ==================================================================
    # Settings persistence
    # ==================================================================

    def _settings_path(self):
        """Return the path to config/settings.json."""
        return os.path.join(self.data_manager.config_dir, SETTINGS_FILENAME)

    def _load_settings(self):
        """Restore UI state (toggles, field values, columns) from disk."""
        s = settings_service.load_settings(self._settings_path())
        if not s:
            return
        # Restore global panel toggles and field values
        self.global_section.set_state(s)
        # Restore optional columns (application_type, sample_by_barcode, etc.)
        if 'optional_columns' in s:
            self.column_section.set_state(s['optional_columns'])

    def _save_settings(self):
        """Persist current UI state to disk for next launch."""
        s = self.global_section.get_state()
        s['optional_columns'] = self.column_section.get_state()
        settings_service.save_settings(self._settings_path(), s)

    def _on_close(self):
        """Save settings, then close the window."""
        logger.info("Application closing")
        self._save_settings()
        self.root.destroy()


def main():
    """Initialize and run the application."""
    root = tk.Tk()
    app = SampleSheetGenerator(root)
    root.mainloop()
