"""
Sample Sheet Generator Application
===================================
Main GUI application for generating Ultima UG100 sample sheets.

This module is a thin **compositor** — it creates the data layer and the
three main UI panels (Global, Column Management, Samples), wires them
together via callbacks, and delegates business logic to the services
layer.

Author: Nika Iremadze
Date: February 20, 2026
"""

import logging
import os
import platform
import re
import subprocess
import tempfile
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from .constants import (
    APP_TITLE, APP_GEOMETRY, APP_VERSION,
    SETTINGS_FILENAME, LOG_FORMAT,
    COL_APP_TYPE, COL_SAMPLE_BY_BARCODE, COL_BARCODE_NUM, COL_BARCODE_SEQ,
    COL_SAMPLE_ID, COL_LIBRARY_NAME,
    CORE_COLUMNS,
    CUSTOM_APPLICATION,
)
from .data_manager import DataManager
from .panels.global_section import GlobalSection
from .panels.column_management import ColumnManagementSection
from .panels.samples_section import SamplesSection
from .panels.viewer_section import SampleSheetViewerSection
from .panels.recipe_section import RecipeViewerSection
from .services.io_service import export_sample_sheet
from .services.sample_service import find_duplicates, find_invalid_characters, clean_special_characters
from .services.barcode_conversion_service import convert_z_to_ug, convert_ug_to_z
from .services import settings_service
from .services import samplesheet_registration_service
from .widgets.dialogs import SampleDBRegisterDialog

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
        """
        Initialize the main application window.
        
        Args:
            root: The Tk root window instance.
        """
        self.root = root
        self.root.title(APP_TITLE)
        self.root.geometry(APP_GEOMETRY)

        logger.info("Application starting — v%s", APP_VERSION)

        # Data layer: handles config and barcode/application data
        self.data_manager = DataManager()

        # SampleDB password, cached in memory for this app session only after a
        # successful registration (never written to disk).
        self._smdb_password = ''

        # Build menu bar and main UI panels
        self._build_menu_bar()
        self._build_ui()

        # Load persisted settings (toggles, columns, etc.)
        self._load_settings()

        # Save settings on window close
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        
        # Bring window to front on launch (after UI is built)
        self.root.after(100, self._bring_to_front)

    def _bring_to_front(self):
        """Bring the application window to the front on launch."""
        try:
            # Use platform-specific approach
            system = platform.system()
            
            if system == "Darwin":  # macOS
                # Use osascript to activate the app (most reliable on macOS)
                app_name = "Python"
                try:
                    subprocess.run(
                        ["osascript", "-e", f'tell app "{app_name}" to activate'],
                        check=False,
                        timeout=1
                    )
                except Exception:
                    pass  # Fall back to tkinter methods
                
            # Try tkinter methods as fallback
            self.root.lift()
            self.root.attributes('-topmost', True)
            self.root.after(100, lambda: self.root.attributes('-topmost', False))
            self.root.focus_force()
            
        except Exception as e:
            logger.warning(f"Could not bring window to front: {e}")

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
        file_menu.add_command(
            label="Register to SampleDB...", command=self._register_to_smdb,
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
        
        # Internal Barcode Mode toggle
        self.internal_mode_var = tk.BooleanVar(value=False)
        edit_menu.add_separator()
        edit_menu.add_checkbutton(
            label="Internal Barcode Mode",
            variable=self.internal_mode_var,
            command=self._toggle_internal_barcode_mode,
            state=tk.NORMAL if self.data_manager.internal_barcodes_available else tk.DISABLED
        )
        
        menubar.add_cascade(label="Edit", menu=edit_menu)

        # --- View menu ---
        view_menu = tk.Menu(menubar, tearoff=0)
        view_menu.add_command(
            label="Sample Sheet Generator",
            command=lambda: self._select_tab("Sample Sheet Generator"),
        )
        view_menu.add_command(
            label="Sample Sheet Viewer",
            command=lambda: self._select_tab("Sample Sheet Viewer"),
        )
        view_menu.add_command(
            label="Recipe Viewer",
            command=lambda: self._select_tab("Recipe Viewer"),
        )
        menubar.add_cascade(label="View", menu=view_menu)

        # --- Help menu ---
        help_menu = tk.Menu(menubar, tearoff=0)
        help_menu.add_command(label="Instructions", command=self._show_instructions)
        help_menu.add_command(label="ReadMe File", command=self._show_readme)
        help_menu.add_command(label="About", command=self._show_about)
        help_menu.add_separator()
        help_menu.add_command(label="Restart App", command=self._confirm_restart)
        menubar.add_cascade(label="Help", menu=help_menu)

    def _confirm_restart(self):
        """Prompt user to confirm restart, then restart if confirmed."""
        if messagebox.askyesno("Restart Application", "Are you sure you want to restart the app? Unsaved changes will be lost."):
            self._restart_app()
    
    def _toggle_internal_barcode_mode(self):
        """Toggle between Z barcodes and internal UG barcodes."""
        try:
            if not self.data_manager.internal_barcodes_available:
                logger.warning("Internal barcodes not available, skipping toggle")
                return
            
            is_internal_mode = self.internal_mode_var.get()
            logger.info(f"=== Toggle Internal Barcode Mode ===")
            logger.info(f"Checkbox state (is_internal_mode): {is_internal_mode}")
            logger.info(f"Previous data_manager.internal_mode: {self.data_manager.internal_mode}")
            
            # Set the mode flag FIRST to ensure dropdowns use correct barcodes
            self.data_manager.internal_mode = is_internal_mode
            logger.info(f"New data_manager.internal_mode: {self.data_manager.internal_mode}")
            
            if is_internal_mode:
                # Switching to internal mode (Z → UG)
                logger.info("Converting Z → UG")
                self._convert_barcodes_z_to_ug()
            else:
                # Switching to external mode (UG → Z)
                logger.info("Converting UG → Z")
                self._convert_barcodes_ug_to_z()
            
            # Log final state
            active_barcodes = list(self.data_manager.get_active_barcodes().keys())[:5]
            logger.info(f"Active barcodes (first 5): {active_barcodes}")
            logger.info(f"=== Toggle Complete ===")
        except Exception as e:
            logger.exception(f"ERROR in _toggle_internal_barcode_mode: {e}")
            messagebox.showerror("Error", f"Error toggling internal barcode mode: {e}")
    
    def _enable_internal_barcode_mode(self):
        """
        Enable internal barcode mode programmatically.
        Called when internal barcodes are detected during paste/import.
        """
        try:
            if not self.data_manager.internal_barcodes_available:
                logger.warning("Internal barcodes not available")
                return
            
            logger.info("=== Enabling Internal Barcode Mode ===")
            
            # Set the checkbox state
            self.internal_mode_var.set(True)
            
            # Set the mode flag
            self.data_manager.internal_mode = True
            
            # Convert existing Z barcodes to UG
            self._convert_barcodes_z_to_ug()
            
            logger.info("=== Internal Barcode Mode Enabled ===")
        except Exception as e:
            logger.exception(f"ERROR in _enable_internal_barcode_mode: {e}")
            messagebox.showerror("Error", f"Error enabling internal barcode mode: {e}")
    
    def _convert_barcodes_z_to_ug(self):
        """Convert all Z barcodes to UG IDs where mappings exist."""
        convert_z_to_ug(
            self.samples_section.samples,
            self.data_manager.z_to_ug,
            self.data_manager.barcodes_internal,
        )
        self._refresh_barcode_ui()
        logger.info("Switched to internal barcode mode (UG IDs)")

    def _convert_barcodes_ug_to_z(self):
        """Convert all UG IDs back to Z barcodes where possible, warn about failures."""
        _, unconvertible_samples = convert_ug_to_z(
            self.samples_section.samples,
            self.data_manager.ug_to_z,
            self.data_manager.barcodes,
        )

        # Show warning if any samples couldn't be converted
        if unconvertible_samples:
            sample_list = '\n'.join(f"  • {sid}" for sid in unconvertible_samples)
            messagebox.showwarning(
                "Cannot Convert All Barcodes",
                f"The following samples use internal barcodes without Z equivalents:\n\n"
                f"{sample_list}\n\n"
                f"These samples will keep their UG IDs."
            )

        self._refresh_barcode_ui()
        logger.info("Switched to external barcode mode (Z IDs)")

    def _refresh_barcode_ui(self):
        """Update barcode dropdown and rebuild tree after conversion."""
        active_options = sorted(self.data_manager.get_active_barcodes().keys())
        self.samples_section.barcode_dropdown.set_completion_list(active_options)
        self.samples_section.rebuild()

    def _restart_app(self):
        """Restart the application by re-executing the Python script."""
        # Persist current UI state (toggles, columns, field values) before restarting
        self._save_settings()
        import sys
        import os
        python = sys.executable
        os.execl(python, python, *sys.argv)  # Replace current process with fresh instance

    def _show_instructions(self):
        """Show user-friendly instructions in a scrollable window."""
        import tkinter.scrolledtext as scrolledtext
        
        instructions = """SAMPLE SHEET GENERATOR - USER GUIDE

=== GETTING STARTED ===

1. GLOBAL SETTINGS (Top Section)
   • Select your Application (e.g., WGS Native, 10x Flex)
   • Choose a Destination from the dropdown
   • Toggle optional fields (destinationTag, baseline_version, CR0ID) if needed
   • Check "Generate MD5 checksum" if you want output_signature in your sample sheet

2. OPTIONAL COLUMNS (Middle Section)
   • Click "+ Add Column" to add custom fields like application_type or sample_by_barcode
   • These columns will appear in your samples table
   • Remove columns you don't need by clicking the X button

3. ADDING SAMPLES (Bottom Section)
   • Click "+ Add Sample" to add a new row
   • Fill in Sample_ID, Library_Name, Barcode_Num
   • Barcode sequences auto-fill when you enter a barcode number
   • Double-click any cell to edit it directly
   • Select multiple rows (Ctrl+Click or Shift+Click) to bulk-edit optional columns

=== KEYBOARD SHORTCUTS ===

Ctrl+Z       Undo (samples, edits, pastes, imports)
Ctrl+Y       Redo
Ctrl+V       Paste samples from clipboard (Excel/CSV compatible)
Double-Click Edit any cell in the samples table
Tab          Move to next cell when editing

=== IMPORTING SAMPLES ===

• Go to File → Import Sample Sheet
• Select a CSV file with [Global] and/or [Samples] sections
• Global settings will auto-populate if present in the file
• Optional columns will be auto-created if found in the CSV
• Non-ASCII characters will be removed automatically (you'll be notified)

=== EXPORTING SAMPLE SHEETS ===

• Click "Export Sample Sheet" button (or File → Export)
• The app checks for duplicate Sample_IDs and Barcodes before export
• Only ASCII characters are exported (required by UG100 platform)
• Your sample sheet will be saved in UG100-compatible CSV format

=== DUPLICATE DETECTION ===

• Duplicate Sample_IDs or Barcodes are highlighted in red
• A red error notice appears at the bottom when duplicates exist
• You cannot export until all duplicates are resolved

=== INTERNAL BARCODE MODE ===

• Available in Edit menu when internal barcodes are configured
• Toggle between external (Z####) and internal (UG-###) barcode IDs
• When enabled, the barcode dropdown shows UG IDs instead of Z barcodes
• Automatically suggested when you import/paste samples with UG IDs
• Converts all existing samples' barcodes when toggled
• Samples with no Z equivalent are preserved with a warning when switching to external mode

=== TIPS ===

• Your settings (toggles, values, window size) are saved between sessions
• Use paste (Ctrl+V) to quickly add multiple samples from Excel
• Application types auto-populate based on your selected application
• New samples remember the last barcode and application_type you used

=== SMDB INTEGRATION ===

• Enable SMDB to download application data from the UMA platform
• Baseline versions become a dropdown when using SMDB data
• Application descriptions show sequencing/analysis recipes and barcode schema

=== HELP MENU ===

• Instructions  —  This user-friendly guide (you're reading it now)
• ReadMe File   —  Full technical documentation
• About         —  Application version and keyboard shortcut reference
• Restart App   —  Restart the application (useful if it freezes)

=== NEED MORE HELP? ===

Check Help → ReadMe File for detailed technical documentation.
"""

        win = tk.Toplevel(self.root)
        win.title("Instructions")
        win.geometry("800x600")
        txt = scrolledtext.ScrolledText(win, wrap=tk.WORD, font=("Consolas", 10))
        txt.insert(tk.END, instructions)
        txt.config(state=tk.DISABLED)
        txt.pack(expand=True, fill=tk.BOTH)

    def _show_readme(self):
        """Show full README.md in a scrollable window."""
        import tkinter.scrolledtext as scrolledtext
        readme_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "README.md")
        try:
            with open(readme_path, "r", encoding="utf-8") as f:
                content = f.read()
        except Exception as e:
            content = f"Could not load README.md: {e}"

        win = tk.Toplevel(self.root)
        win.title("ReadMe File")
        win.geometry("800x600")
        txt = scrolledtext.ScrolledText(win, wrap=tk.WORD, font=("Consolas", 11))
        txt.insert(tk.END, content)
        txt.config(state=tk.DISABLED)
        txt.pack(expand=True, fill=tk.BOTH)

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
        """Create the main layout: a Generator tab and a Viewer tab."""
        # Configure root grid so the notebook fills the window.
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)

        # Top-level tabbed interface.
        self.notebook = ttk.Notebook(self.root)
        self.notebook.grid(row=0, column=0, sticky='nsew')

        # --- Generator tab ---
        generator_tab = ttk.Frame(self.notebook)
        self.notebook.add(generator_tab, text="Sample Sheet Generator")
        self._build_generator_tab(generator_tab)

        # --- Viewer tab ---
        viewer_tab = ttk.Frame(self.notebook)
        self.notebook.add(viewer_tab, text="Sample Sheet Viewer")
        self._build_viewer_tab(viewer_tab)

        # --- Recipe Viewer tab ---
        recipe_tab = ttk.Frame(self.notebook)
        self.notebook.add(recipe_tab, text="Recipe Viewer")
        self._build_recipe_tab(recipe_tab)

        # Scope mousewheel scrolling to the active tab (the generator canvas
        # should not capture scrolling while the viewer tab is shown).
        self.notebook.bind('<<NotebookTabChanged>>', self._on_tab_changed)

    def _build_generator_tab(self, parent):
        """Create the generator layout: Global → Columns → Samples → Buttons."""
        # Container frame holds the canvas and vertical scrollbar with proper layout
        container = ttk.Frame(parent)
        container.grid(row=0, column=0, sticky='nsew')

        # Configure grid weights for proper resizing behavior
        parent.columnconfigure(0, weight=1)
        parent.rowconfigure(0, weight=1)
        container.columnconfigure(0, weight=1)  # Canvas expands horizontally
        container.rowconfigure(0, weight=1)    # Canvas expands vertically
        
        # Canvas widget enables vertical scrolling of content
        self.canvas = tk.Canvas(container, highlightthickness=0)
        self.canvas.grid(row=0, column=0, sticky='nsew')
        
        # Vertical scrollbar integrated with canvas
        v_scrollbar = ttk.Scrollbar(container, orient=tk.VERTICAL, command=self.canvas.yview)
        v_scrollbar.grid(row=0, column=1, sticky='ns')
        self.canvas.configure(yscrollcommand=v_scrollbar.set)
        
        # Interior frame holds all UI panels (Global, Columns, Samples, Buttons)
        main_frame = ttk.Frame(self.canvas, padding="10")
        self.canvas_window = self.canvas.create_window((0, 0), window=main_frame, anchor='nw')
        
        # Configure layout: row 2 (samples) gets expandable space
        main_frame.columnconfigure(0, weight=1)
        main_frame.rowconfigure(2, weight=1)
        
        # Dynamically update canvas scroll region when content size changes
        def _on_frame_configure(event=None):
            self.canvas.configure(scrollregion=self.canvas.bbox('all'))
        
        main_frame.bind('<Configure>', _on_frame_configure)
        
        # Stretch interior frame to match canvas width for consistent layout
        def _on_canvas_configure(event):
            canvas_width = event.width
            self.canvas.itemconfig(self.canvas_window, width=canvas_width)
        
        self.canvas.bind('<Configure>', _on_canvas_configure)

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
            on_enable_internal_mode=self._enable_internal_barcode_mode,
        )
        self.samples_section.grid(row=2, column=0, sticky='nsew', pady=(0, 10))
        self.samples_section.bind_root(self.root)

        # --- Action buttons ---
        btn_frame = ttk.Frame(main_frame)
        btn_frame.grid(row=3, column=0, sticky='ew')

        ttk.Button(btn_frame, text="Export Sample Sheet",
                   command=self._export).pack(side=tk.RIGHT, padx=5)
        ttk.Button(btn_frame, text="Register to SampleDB",
                   command=self._register_to_smdb).pack(side=tk.RIGHT, padx=5)
        
        # Enable mousewheel scrolling AFTER all widgets are created
        self._bind_mousewheel()

    def _build_viewer_tab(self, parent):
        """Create the Sample Sheet Viewer tab."""
        parent.columnconfigure(0, weight=1)
        parent.rowconfigure(0, weight=1)

        self.viewer_section = SampleSheetViewerSection(
            parent,
            data_manager=self.data_manager,
            get_smdb_url=lambda: self.global_section.smdb_base_url,
            get_smdb_email=lambda: self.global_section.smdb_email,
            get_password=lambda: self._smdb_password,
            set_password=self._set_smdb_password,
            set_smdb_url=self._set_smdb_base_url,
            set_smdb_email=self._set_smdb_email,
            on_copy_to_generator=self._copy_pool_to_generator,
        )
        self.viewer_section.grid(row=0, column=0, sticky='nsew')

    def _build_recipe_tab(self, parent):
        """Create the Recipe Viewer tab."""
        parent.columnconfigure(0, weight=1)
        parent.rowconfigure(0, weight=1)

        self.recipe_section = RecipeViewerSection(
            parent,
            get_smdb_url=lambda: self.global_section.smdb_base_url,
            get_smdb_email=lambda: self.global_section.smdb_email,
            get_password=lambda: self._smdb_password,
            set_password=self._set_smdb_password,
            set_smdb_url=self._set_smdb_base_url,
            set_smdb_email=self._set_smdb_email,
        )
        self.recipe_section.grid(row=0, column=0, sticky='nsew')

    def _set_smdb_password(self, password):
        """Cache the SampleDB password in memory for this session."""
        self._smdb_password = password

    def _set_smdb_base_url(self, url):
        """Persist the SampleDB base URL (shared with the generator)."""
        self.global_section.smdb_base_url = url

    def _set_smdb_email(self, email):
        """Persist the UMA email (shared with the generator)."""
        self.global_section.smdb_email = email

    def _copy_pool_to_generator(self, global_data, samples):
        """Load a viewer pool's [Global] data and samples into the generator.

        Invoked by the Sample Sheet Viewer's "Copy to Generator" action so the
        user can build a similar sample sheet. Replaces the current samples
        (after confirmation) and switches to the generator tab.
        """
        if self.samples_section.samples:
            if not messagebox.askyesno(
                    "Replace current samples?",
                    "Copying this sample sheet will replace the samples "
                    "currently in the generator.\n\nContinue?"):
                return

        if global_data:
            self.global_section.set_global_data(global_data)

        # Auto-add any optional columns referenced by the copied samples
        # (e.g. application_type) before loading the rows.
        existing = {c['name'] for c in self.column_section.optional_columns}
        new_cols = []
        for s in samples:
            for key in s:
                if key in CORE_COLUMNS or key in existing or key in new_cols:
                    continue
                new_cols.append(key)
        if new_cols:
            self._on_columns_detected(new_cols)

        self.samples_section.load_samples(samples)
        self._select_tab("Sample Sheet Generator")
        messagebox.showinfo(
            "Copied to Generator",
            f"Loaded {len(samples)} sample(s) into the Sample Sheet Generator.")

    def _select_tab(self, tab_text):
        """Switch the notebook to the tab whose label matches ``tab_text``."""
        for tab_id in self.notebook.tabs():
            if self.notebook.tab(tab_id, "text") == tab_text:
                self.notebook.select(tab_id)
                return

    def _on_tab_changed(self, _event=None):
        """Activate generator scrolling only while its tab is selected."""
        try:
            current = self.notebook.select()
            text = self.notebook.tab(current, "text")
        except tk.TclError:
            return
        if text == "Sample Sheet Generator":
            self._bind_mousewheel()
        else:
            self._unbind_mousewheel()
            if text == "Sample Sheet Viewer":
                self.viewer_section.prefill_credentials()
            elif text == "Recipe Viewer":
                self.recipe_section.prefill_credentials()

    def _bind_mousewheel(self):
        """Bind mousewheel/trackpad scrolling to canvas for all platforms."""
        _is_mac = platform.system() == 'Darwin'

        def _on_mousewheel(event):
            # macOS sends small delta values (±1..±5); Windows sends multiples of ±120
            if _is_mac:
                self.canvas.yview_scroll(int(-1 * event.delta), "units")
            else:
                self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
        
        def _on_linux_scroll_up(event):
            self.canvas.yview_scroll(-1, "units")
        
        def _on_linux_scroll_down(event):
            self.canvas.yview_scroll(1, "units")
        
        # Bind to canvas itself
        self.canvas.bind("<MouseWheel>", _on_mousewheel)
        self.canvas.bind("<Button-4>", _on_linux_scroll_up)
        self.canvas.bind("<Button-5>", _on_linux_scroll_down)
        
        # Also bind at root level with bind_all for global coverage
        # This ensures scrolling works when mouse is over any child widget
        self.root.bind_all("<MouseWheel>", _on_mousewheel)
        self.root.bind_all("<Button-4>", _on_linux_scroll_up)
        self.root.bind_all("<Button-5>", _on_linux_scroll_down)

    def _unbind_mousewheel(self):
        """Remove global mousewheel bindings (used when leaving the generator tab)."""
        for sequence in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            self.root.unbind_all(sequence)

    # ==================================================================
    # Inter-panel callbacks
    # ==================================================================

    def _on_application_change(self, app_name):
        """Global application changed → update samples input."""
        version = self.global_section.get_baseline_version()
        self.samples_section.update_application_type(app_name, version)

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

    def _suggested_export_filename(self, samples):
        """Suggest a CSV filename from the CR0ID + compacted library names.

        Falls back to the application name (or 'sample_sheet') when a pool name
        cannot be derived. The returned name is filesystem-safe and ends in
        ``.csv``.
        """
        global_data = self.global_section.get_global_data()
        name = samplesheet_registration_service.build_library_pool_name(
            global_data, samples)
        if not name:
            name = self.global_section.get_current_application() or 'sample_sheet'
        safe_name = re.sub(r'[^A-Za-z0-9._-]', '_', name) or 'sample_sheet'
        return f"{safe_name}.csv"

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
        
        # Check for special characters and offer to auto-fix
        invalid_info = find_invalid_characters(samples)
        if invalid_info['invalid_sample_ids'] or invalid_info['invalid_library_names']:
            msg = "Special characters detected!\n\n"
            msg += "Only letters, numbers, hyphens (-), underscores (_), and periods (.) are allowed.\n\n"
            if invalid_info['invalid_sample_ids']:
                msg += f"Invalid Sample_IDs ({len(invalid_info['invalid_sample_ids'])}):\n"
                for sid in invalid_info['invalid_sample_ids'][:10]:  # Show first 10
                    msg += f"  - {sid}\n"
                if len(invalid_info['invalid_sample_ids']) > 10:
                    msg += f"  ... and {len(invalid_info['invalid_sample_ids']) - 10} more\n"
            if invalid_info['invalid_library_names']:
                msg += f"\nInvalid Library_names ({len(invalid_info['invalid_library_names'])}):\n"
                for lib in invalid_info['invalid_library_names'][:10]:  # Show first 10
                    msg += f"  - {lib}\n"
                if len(invalid_info['invalid_library_names']) > 10:
                    msg += f"  ... and {len(invalid_info['invalid_library_names']) - 10} more\n"
            msg += "\nWould you like to automatically remove special characters and export?"
            
            response = messagebox.askyesno("Special Characters Detected", msg, icon='warning')
            if not response:
                return
            
            # Auto-fix: remove special characters from invalid fields
            for sample in samples:
                if sample.get(COL_SAMPLE_ID) in invalid_info['invalid_sample_ids']:
                    sample[COL_SAMPLE_ID] = clean_special_characters(sample[COL_SAMPLE_ID])
                if sample.get(COL_LIBRARY_NAME) in invalid_info['invalid_library_names']:
                    sample[COL_LIBRARY_NAME] = clean_special_characters(sample[COL_LIBRARY_NAME])

        # Block export if any Index_Barcode_Num is missing
        empty_barcodes = []
        for idx, sample in enumerate(samples):
            barcode = sample.get(COL_BARCODE_NUM, '').strip()
            if not barcode:
                sample_id = sample.get(COL_SAMPLE_ID, f'Row {idx + 1}')
                empty_barcodes.append(sample_id)
        
        if empty_barcodes:
            msg = "Cannot export: Missing Index_Barcode_Num!\n\n"
            msg += f"The following {len(empty_barcodes)} sample(s) have no barcode:\n"
            for sid in empty_barcodes[:10]:  # Show first 10
                msg += f"  - {sid}\n"
            if len(empty_barcodes) > 10:
                msg += f"  ... and {len(empty_barcodes) - 10} more\n"
            msg += "\nPlease assign barcodes to all samples before exporting."
            messagebox.showerror("Export Error", msg)
            return

        filename = filedialog.asksaveasfilename(
            title="Save Sample Sheet",
            defaultextension=".csv",
            initialfile=self._suggested_export_filename(samples),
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
    # SampleDB registration
    # ==================================================================

    def _register_to_smdb(self):
        """Register the current sample sheet with SampleDB as a library pool."""
        samples = self.samples_section.samples
        if not samples:
            messagebox.showwarning(
                "No Samples",
                "Please add at least one sample before registering.")
            return

        # SampleDB registration requires the rich application metadata that only
        # the SMDB-format applications.csv provides.
        if not getattr(self.data_manager, 'use_smdb_applications', False):
            messagebox.showwarning(
                "SMDB Mode Required",
                "Registering with SampleDB requires SMDB application data.\n\n"
                "Enable 'Use SMDB applications' and download applications from "
                "SMDB before registering.")
            return

        application = self.global_section.get_current_application()
        if application == CUSTOM_APPLICATION or not application:
            messagebox.showwarning(
                "Application Required",
                "Please select a valid (non-custom) application before "
                "registering with SampleDB.")
            return

        mapping_id = self.global_section.get_application_mapping_id()
        if not mapping_id:
            messagebox.showwarning(
                "Application Mapping Not Found",
                "Could not resolve a SampleDB application mapping ID for the "
                f"selected application '{application}' and its version.\n\n"
                "Make sure a version is selected and applications were "
                "downloaded from SMDB.")
            return

        # Block registration on duplicates, mirroring the export guard.
        dup_info = find_duplicates(samples)
        if dup_info['sample_id_duplicates'] or dup_info['barcode_duplicates']:
            messagebox.showerror(
                "Registration Error",
                "Cannot register: duplicate Sample_IDs or Barcodes detected.\n"
                "Please resolve duplicates before registering.")
            return

        global_data = self.global_section.get_global_data()
        max_flag = global_data.get('Max', '').strip().upper() == 'TRUE'
        smdb_url = self.global_section.smdb_base_url
        smdb_email = self.global_section.smdb_email

        # Suggest a library pool name: CR0ID (if any) + compacted library names,
        # falling back to the application name when neither is available.
        suggested_name = samplesheet_registration_service.build_library_pool_name(
            global_data, samples) or application

        def _register(email, password, url, pool_name, tube_barcode, progress_fn):
            # With a tube barcode -> create a registered library pool.
            # Without one -> upload the CSV so it appears as a "New" sample
            # sheet in SampleDB until a tube barcode is added later.
            if tube_barcode:
                payload = samplesheet_registration_service.build_payload(
                    library_pool_name=pool_name,
                    application_mapping_id=mapping_id,
                    max_flag=max_flag,
                    global_data=global_data,
                    samples=samples,
                    library_tube_barcode=tube_barcode,
                )
                return samplesheet_registration_service.register_library_pool(
                    url, email, password, payload, progress_callback=progress_fn,
                )

            # No tube barcode: generate the CSV and upload it as a new sheet.
            safe_name = re.sub(r'[^A-Za-z0-9._-]', '_', pool_name) or 'sample_sheet'
            tmp_dir = tempfile.mkdtemp(prefix='ssgen_upload_')
            file_path = os.path.join(tmp_dir, f"{safe_name}.csv")
            try:
                export_sample_sheet(
                    file_path,
                    global_data=global_data,
                    samples=samples,
                    optional_columns=self.column_section.optional_columns,
                    application_types=self.data_manager.application_types,
                )
            except Exception as e:
                return False, f"Error generating sample sheet CSV: {e}"
            return samplesheet_registration_service.upload_sample_sheet(
                url, email, password, file_path, progress_callback=progress_fn,
            )

        dlg = SampleDBRegisterDialog(
            self.root,
            initial_url=smdb_url,
            initial_email=smdb_email,
            initial_password=self._smdb_password,
            library_pool_name=suggested_name,
            sample_count=len(samples),
            register_callback=_register,
        )
        dlg.wait_for_close()

        # Persist URL and email entered in the dialog for next time. Cache the
        # password in memory for this session only after a successful login.
        if dlg.result:
            if dlg.result.get('url'):
                self.global_section.smdb_base_url = dlg.result['url']
            if dlg.result.get('email'):
                self.global_section.smdb_email = dlg.result['email']
            if dlg.result.get('success') and dlg.result.get('password'):
                self._smdb_password = dlg.result['password']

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
                os.startfile(config_path)  # type: ignore  # Windows-only method
            elif system == "Darwin":  # macOS
                subprocess.run(["open", config_path], check=False)
            else:  # Linux
                subprocess.run(["xdg-open", config_path], check=False)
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
        # Restore global section state (application, destination, toggles, etc.)
        self.global_section.set_state(s)
        # Restore optional columns list (application_type, sample_by_barcode, custom columns)
        if 'optional_columns' in s:
            self.column_section.set_state(s['optional_columns'])
        # Restore internal barcode mode if available
        if 'internal_barcode_mode' in s and self.data_manager.internal_barcodes_available:
            self.internal_mode_var.set(s['internal_barcode_mode'])
            if s['internal_barcode_mode']:
                self.data_manager.internal_mode = True
                self._convert_barcodes_z_to_ug()
        
        # Restore samples tree height
        if 'samples_tree_height' in s:
            self.samples_section.set_tree_height(s['samples_tree_height'])
        
        # Force layout update to ensure all restored widgets are properly rendered
        self.root.update_idletasks()
        # Recalculate canvas scroll region after widgets are laid out
        self.canvas.configure(scrollregion=self.canvas.bbox('all'))

    def _save_settings(self):
        """Persist current UI state to disk for next launch."""
        s = self.global_section.get_state()
        s['optional_columns'] = self.column_section.get_state()
        s['internal_barcode_mode'] = self.internal_mode_var.get()
        s['samples_tree_height'] = self.samples_section.get_tree_height()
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
