"""
Sample Sheet Generator Application
===================================
Main GUI application for generating Ultima UG100 sample sheets.

Author: Nika Iremadze
Date: February 15, 2026
"""

import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import csv
import json
import os
import re
import platform
import subprocess
import threading

from .data_manager import DataManager
from .smdb_downloader import download_applications


class SampleSheetGenerator:
    """
    Main GUI application for generating Ultima UG100 sample sheets.
    """
    
    def __init__(self, root):
        """
        Initialize the GUI application.
        
        Args:
            root: The tkinter root window
        """
        self.root = root
        self.root.title("Ultima UG100 Sample Sheet Generator")
        self.root.geometry("1200x800")
        
        # Initialize data manager
        self.data_manager = DataManager()
        
        # Sample data storage
        self.samples = []  # List of dictionaries containing sample data
        
        # Optional columns management
        self.optional_columns = []  # List of optional column definitions
        # Format: [{'name': 'column_name', 'type': 'dropdown'/'checkbox'/'text', 'options': [...] or None}]
        
        # SMDB base URL (persisted in settings)
        self.smdb_base_url = ''
        
        # Build the GUI
        self.create_widgets()
        
        # Load saved settings (toggle states, etc.)
        self.load_settings()
        
        # Save settings on window close
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
    
    # ========================================================================
    # GUI CREATION METHODS
    # ========================================================================
    
    def create_widgets(self):
        """Create and layout all GUI widgets."""
        
        # Main container with padding
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # Configure grid weights for resizing
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(0, weight=1)
        main_frame.rowconfigure(2, weight=1)
        
        # Create sections
        self.create_global_section(main_frame)
        self.create_column_management_section(main_frame)
        self.create_samples_section(main_frame)
        self.create_buttons_section(main_frame)
    
    def create_global_section(self, parent):
        """
        Create the [Global] metadata section.
        
        Args:
            parent: Parent widget to attach this section to
        """
        # Section frame
        global_frame = ttk.LabelFrame(parent, text="[Global] Section - Metadata", padding="10")
        global_frame.grid(row=0, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
        global_frame.columnconfigure(1, minsize=250)
        global_frame.columnconfigure(2, weight=1)
        
        # application field (row 0 - top of global section)
        ttk.Label(global_frame, text="application:").grid(row=0, column=0, sticky=tk.W, pady=5)
        
        app_frame = ttk.Frame(global_frame)
        app_frame.grid(row=0, column=1, sticky=(tk.W, tk.E), pady=5, padx=(5, 0))
        app_frame.columnconfigure(1, weight=1)
        
        # Default to "WGS Native" if available
        default_app = "WGS Native" if "WGS Native" in self.data_manager.applications else ""
        self.application_var = tk.StringVar(value=default_app)
        self.application_dropdown = ttk.Combobox(app_frame, textvariable=self.application_var,
                                                 values=self.data_manager.applications, width=30, state='readonly')
        self.application_dropdown.grid(row=0, column=0, sticky=tk.W)
        self.application_dropdown.bind('<<ComboboxSelected>>', self.on_application_change)
        self._setup_autocomplete(self.application_dropdown, self.data_manager.applications)
        
        # Custom entry for application (hidden by default)
        self.application_custom = ttk.Entry(app_frame, width=40)
        self.application_custom.grid(row=0, column=1, sticky=(tk.W, tk.E), padx=(5, 0))
        self.application_custom.grid_remove()  # Hide initially
        
        # Description label for application (column 2, always visible)
        self.application_desc_label = ttk.Label(global_frame, text="", foreground="gray", font=('TkDefaultFont', 9, 'italic'))
        self.application_desc_label.grid(row=0, column=2, sticky=tk.W, padx=(10, 0), pady=5)
        self.update_application_description()
        
        # destinationTag field (row 1 - with toggle checkbox)
        dest_label_frame = ttk.Frame(global_frame)
        dest_label_frame.grid(row=1, column=0, sticky=tk.W, pady=5)
        
        self.destination_enabled_var = tk.BooleanVar(value=True)
        self.destination_checkbox = ttk.Checkbutton(
            dest_label_frame, text="destinationTag:",
            variable=self.destination_enabled_var,
            command=self.on_destination_toggle
        )
        self.destination_checkbox.grid(row=0, column=0, sticky=tk.W)
        
        # Frame to hold dropdown and custom entry
        self.dest_frame = ttk.Frame(global_frame)
        self.dest_frame.grid(row=1, column=1, sticky=tk.W, pady=5, padx=(5, 0))
        self.dest_frame.columnconfigure(1, weight=1)
        
        self.destination_var = tk.StringVar(value="ultima")
        self.destination_dropdown = ttk.Combobox(self.dest_frame, textvariable=self.destination_var, 
                                                 values=self.data_manager.destinations, width=20, state='readonly')
        self.destination_dropdown.grid(row=0, column=0, sticky=tk.W)
        self.destination_dropdown.bind('<<ComboboxSelected>>', self.on_destination_change)
        self._setup_autocomplete(self.destination_dropdown, self.data_manager.destinations)
        
        # Custom entry for destinationTag (hidden by default)
        self.destination_custom = ttk.Entry(self.dest_frame, width=30)
        self.destination_custom.grid(row=0, column=1, sticky=(tk.W, tk.E), padx=(5, 0))
        self.destination_custom.grid_remove()  # Hide initially
        
        # Description label for destinationTag (column 2, always visible)
        self.destination_desc_label = ttk.Label(global_frame, text="", foreground="gray", font=('TkDefaultFont', 9, 'italic'))
        self.destination_desc_label.grid(row=1, column=2, sticky=tk.W, padx=(10, 0), pady=5)
        
        # Set initial description
        self.update_destination_description()
        
        # baseline_version field (row 2 - with toggle checkbox)
        baseline_label_frame = ttk.Frame(global_frame)
        baseline_label_frame.grid(row=2, column=0, sticky=tk.W, pady=5)
        
        self.baseline_enabled_var = tk.BooleanVar(value=False)
        self.baseline_checkbox = ttk.Checkbutton(
            baseline_label_frame, text="baseline_version:",
            variable=self.baseline_enabled_var,
            command=self.on_baseline_toggle
        )
        self.baseline_checkbox.grid(row=0, column=0, sticky=tk.W)
        
        self.baseline_version_var = tk.StringVar(value="")
        self.baseline_version = ttk.Combobox(global_frame, textvariable=self.baseline_version_var, width=28)
        self.baseline_version.grid(row=2, column=1, sticky=tk.W, pady=5, padx=(5, 0))
        self.baseline_version.grid_remove()  # Hidden by default (unchecked)
        
        # Description label for baseline_version (column 2, always visible)
        self.baseline_desc_label = ttk.Label(global_frame, text="Specific Baseline Version (i.e. 1.9.0.0, 0.0.0.0.1). Leaving blank will default to newest version.", foreground="gray", font=('TkDefaultFont', 9, 'italic'))
        self.baseline_desc_label.grid(row=2, column=2, sticky=tk.W, padx=(10, 0), pady=5)
        
        # CR0ID field (row 3 - with toggle checkbox)
        cr0id_label_frame = ttk.Frame(global_frame)
        cr0id_label_frame.grid(row=3, column=0, sticky=tk.W, pady=5)
        
        self.cr0id_enabled_var = tk.BooleanVar(value=False)
        self.cr0id_checkbox = ttk.Checkbutton(
            cr0id_label_frame, text="CR0ID:",
            variable=self.cr0id_enabled_var,
            command=self.on_cr0id_toggle
        )
        self.cr0id_checkbox.grid(row=0, column=0, sticky=tk.W)
        
        self.cr0id = ttk.Entry(global_frame, width=30)
        self.cr0id.grid(row=3, column=1, sticky=tk.W, pady=5, padx=(5, 0))
        self.cr0id.grid_remove()  # Hidden by default (unchecked)
        
        # Description label for CR0ID (column 2, always visible)
        self.cr0id_desc_label = ttk.Label(global_frame, text="Customer Project Code (i.e. CR0-679, CR0-433-001)", foreground="gray", font=('TkDefaultFont', 9, 'italic'))
        self.cr0id_desc_label.grid(row=3, column=2, sticky=tk.W, padx=(10, 0), pady=5)
        
        # Generate MD5 checksum field (row 4 - simple checkbox, no entry field needed)
        self.md5_enabled_var = tk.BooleanVar(value=False)
        self.md5_checkbox = ttk.Checkbutton(
            global_frame, text="Enable Output Signature",
            variable=self.md5_enabled_var
        )
        self.md5_checkbox.grid(row=4, column=0, sticky=tk.W, pady=5)
        
        # Description label for MD5 checksum (column 2, always visible)
        self.md5_desc_label = ttk.Label(global_frame, text="Generate MD5 checksum", foreground="gray", font=('TkDefaultFont', 9, 'italic'))
        self.md5_desc_label.grid(row=4, column=2, sticky=tk.W, padx=(10, 0), pady=5)

        # -----------------------------------------------------------------
        # SMDB Applications toggle (row 5) + Download button (row 6)
        # -----------------------------------------------------------------
        self.smdb_enabled_var = tk.BooleanVar(value=False)
        self.smdb_checkbox = ttk.Checkbutton(
            global_frame, text="Use SMDB Applications",
            variable=self.smdb_enabled_var,
            command=self.on_smdb_toggle,
        )
        self.smdb_checkbox.grid(row=5, column=0, sticky=tk.W, pady=5)

        self.smdb_desc_label = ttk.Label(
            global_frame,
            text="Switch to applications downloaded from SMDB (requires download first)",
            foreground="gray", font=('TkDefaultFont', 9, 'italic'),
        )
        self.smdb_desc_label.grid(row=5, column=2, sticky=tk.W, padx=(10, 0), pady=5)

        self.smdb_download_btn = ttk.Button(
            global_frame, text="Download Applications from SMDB",
            command=self.on_smdb_download,
        )
        self.smdb_download_btn.grid(row=6, column=0, columnspan=2, sticky=tk.W, pady=5)

        self.smdb_status_label = ttk.Label(
            global_frame, text="", foreground="gray",
            font=('TkDefaultFont', 9, 'italic'),
        )
        self.smdb_status_label.grid(row=6, column=2, sticky=tk.W, padx=(10, 0), pady=5)
    
    def create_column_management_section(self, parent):
        """
        Create the optional columns management section.
        
        Args:
            parent: Parent widget to attach this section to
        """
        # Section frame
        column_frame = ttk.LabelFrame(parent, text="Optional Sample Columns", padding="10")
        column_frame.grid(row=1, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
        column_frame.columnconfigure(0, weight=1)
        
        # Buttons frame
        buttons_frame = ttk.Frame(column_frame)
        buttons_frame.grid(row=0, column=0, sticky=tk.W)
        
        ttk.Button(buttons_frame, text="+ Add application_type", 
                  command=self.add_application_type_column).grid(row=0, column=0, padx=(0, 5))
        ttk.Button(buttons_frame, text="+ Add sample_by_barcode", 
                  command=self.add_sample_by_barcode_column).grid(row=0, column=1, padx=5)
        ttk.Button(buttons_frame, text="+ Add Custom Column", 
                  command=self.add_custom_column).grid(row=0, column=2, padx=5)
        
        # Active columns display
        self.columns_display_frame = ttk.Frame(column_frame)
        self.columns_display_frame.grid(row=1, column=0, sticky=(tk.W, tk.E), pady=(10, 0))
        
        self.update_columns_display()
    
    def create_samples_section(self, parent):
        """
        Create the [Samples] section with a table for sample data entry.
        
        Args:
            parent: Parent widget to attach this section to
        """
        # Section frame
        self.samples_frame = ttk.LabelFrame(parent, text="[Samples] Section - Sample Data", padding="10")
        self.samples_frame.grid(row=2, column=0, sticky=(tk.W, tk.E, tk.N, tk.S), pady=(0, 10))
        self.samples_frame.columnconfigure(0, weight=1)
        self.samples_frame.rowconfigure(1, weight=1)
        
        # Create the input fields section
        self.create_sample_input_fields()
    
    def create_sample_input_fields(self):
        """Create or rebuild the sample input fields section."""
        # Destroy existing input frame if it exists
        if hasattr(self, 'input_frame'):
            self.input_frame.destroy()
        
        # Input fields for adding samples
        self.input_frame = ttk.Frame(self.samples_frame)
        self.input_frame.grid(row=0, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
        
        # Dictionary to store optional column widgets
        self.optional_widgets = {}
        
        current_row = 0
        current_col = 0
        
        # Sample_ID
        ttk.Label(self.input_frame, text="Sample_ID:").grid(row=current_row, column=current_col, sticky=tk.W, padx=(0, 5))
        current_col += 1
        self.sample_id_entry = ttk.Entry(self.input_frame, width=20)
        self.sample_id_entry.grid(row=current_row, column=current_col, padx=5)
        current_col += 1
        
        # Library_name
        ttk.Label(self.input_frame, text="Library_name:").grid(row=current_row, column=current_col, sticky=tk.W, padx=(10, 5))
        current_col += 1
        self.library_name_entry = ttk.Entry(self.input_frame, width=20)
        self.library_name_entry.grid(row=current_row, column=current_col, padx=5)
        current_col += 1
        
        # Index_Barcode_Num
        ttk.Label(self.input_frame, text="Index_Barcode:").grid(row=current_row, column=current_col, sticky=tk.W, padx=(10, 5))
        current_col += 1
        self.barcode_var = tk.StringVar()
        barcode_options = list(self.data_manager.barcodes.keys())
        self.barcode_dropdown = ttk.Combobox(self.input_frame, textvariable=self.barcode_var,
                                             values=barcode_options, width=18, state='readonly')
        self.barcode_dropdown.grid(row=current_row, column=current_col, padx=5)
        self.barcode_dropdown.bind('<<ComboboxSelected>>', self.on_barcode_change)
        self._setup_autocomplete(self.barcode_dropdown, barcode_options)
        current_col += 1
        
        # Index_Barcode_Sequence (auto-filled or custom)
        ttk.Label(self.input_frame, text="Sequence:").grid(row=current_row, column=current_col, sticky=tk.W, padx=(10, 5))
        current_col += 1
        self.barcode_sequence_entry = ttk.Entry(self.input_frame, width=20)
        self.barcode_sequence_entry.grid(row=current_row, column=current_col, padx=5)
        current_col += 1
        
        # Add optional column inputs if any
        if self.optional_columns:
            # Move to next row for optional columns
            current_row += 1
            current_col = 0
            
            for col in self.optional_columns:
                # Add spacing after every 3 fields
                if current_col >= 6:
                    current_row += 1
                    current_col = 0
                
                ttk.Label(self.input_frame, text=f"{col['name']}:").grid(row=current_row, column=current_col, sticky=tk.W, padx=(10 if current_col > 0 else 0, 5))
                current_col += 1
                
                if col['type'] == 'dropdown':
                    var = tk.StringVar()
                    widget = ttk.Combobox(self.input_frame, textvariable=var,
                                         values=col['options'], width=18, state='readonly')
                    self._setup_autocomplete(widget, col['options'] or [])
                    self.optional_widgets[col['name']] = {'widget': widget, 'var': var, 'type': 'dropdown'}
                    
                    # Auto-populate application_type from selected application
                    if col['name'] == 'application_type':
                        app_name = self.application_var.get()
                        # Handle custom application entry
                        if app_name == "Custom (Enter manually)":
                            app_name = self.application_custom.get().strip()
                        
                        if app_name and app_name in self.data_manager.application_types:
                            var.set(self.data_manager.application_types[app_name])
                
                elif col['type'] == 'checkbox':
                    var = tk.BooleanVar()
                    widget = ttk.Checkbutton(self.input_frame, variable=var)
                    self.optional_widgets[col['name']] = {'widget': widget, 'var': var, 'type': 'checkbox'}
                
                else:  # text
                    widget = ttk.Entry(self.input_frame, width=20)
                    self.optional_widgets[col['name']] = {'widget': widget, 'var': None, 'type': 'text'}
                
                widget.grid(row=current_row, column=current_col, padx=5)
                current_col += 1
        
        # Add Sample button - always on a new row at the end
        current_row += 1
        self.add_sample_btn = ttk.Button(self.input_frame, text="Add Sample", command=self.add_sample)
        self.add_sample_btn.grid(row=current_row, column=0, columnspan=2, pady=(10, 0), sticky=tk.W)
        
        # Create tree and management buttons if not already created
        if not hasattr(self, 'samples_tree'):
            self.create_samples_tree_and_buttons()
    
    def create_samples_tree_and_buttons(self):
        """Create the treeview and management buttons (called once)."""
        # Treeview for displaying samples
        tree_frame = ttk.Frame(self.samples_frame)
        tree_frame.grid(row=1, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        tree_frame.columnconfigure(0, weight=1)
        tree_frame.rowconfigure(0, weight=1)
        
        # Create Treeview with scrollbar
        columns = ("Select", "Sample_ID", "Library_name", "Index_Barcode_Num", "Index_Barcode_Sequence")
        self.samples_tree = ttk.Treeview(tree_frame, columns=columns, show='headings', height=15, selectmode='none')
        
        # Define column headings
        self.samples_tree.heading("Select", text="\u2713")
        self.samples_tree.column("Select", width=40, anchor=tk.CENTER, stretch=False)
        for col in columns[1:]:  # Skip "Select"
            self.samples_tree.heading(col, text=col)
            self.samples_tree.column(col, width=200)
        
        # Configure tags for duplicate highlighting
        self.samples_tree.tag_configure('duplicate', background='#ffcccc', foreground='#cc0000')
        
        # Add scrollbar
        scrollbar = ttk.Scrollbar(tree_frame, orient=tk.VERTICAL, command=self.samples_tree.yview)
        self.samples_tree.configure(yscroll=scrollbar.set)
        
        # Layout tree and scrollbar
        self.samples_tree.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        scrollbar.grid(row=0, column=1, sticky=(tk.N, tk.S))
        
        # Bind paste event to treeview
        self.samples_tree.bind('<Control-v>', self.paste_samples)
        # Handle single click for checkbox toggle
        self.samples_tree.bind('<ButtonPress-1>', self._on_tree_button_press)
        # Bind double-click event to inline edit cell
        self.samples_tree.bind('<Double-Button-1>', self._on_tree_double_click)
        # Bind Escape to cancel inline edit
        self.root.bind('<Escape>', self._cancel_inline_edit)
        # Dismiss inline editor when clicking outside of it
        self.root.bind('<Button-1>', self._on_root_click, add='+')
        
        # Track active inline editor
        self._inline_editor = None
        
        # Buttons for managing samples
        manage_frame = ttk.Frame(self.samples_frame)
        manage_frame.grid(row=2, column=0, sticky=tk.W, pady=(10, 0))
        
        ttk.Button(manage_frame, text="Select All", command=self._select_all_samples).grid(row=0, column=0, padx=(0, 5))
        ttk.Button(manage_frame, text="Deselect All", command=self._deselect_all_samples).grid(row=0, column=1, padx=5)
        ttk.Button(manage_frame, text="Remove Selected", command=self.remove_sample).grid(row=0, column=2, padx=5)
        ttk.Button(manage_frame, text="Clear All", command=self.clear_all_samples).grid(row=0, column=3, padx=5)
        ttk.Button(manage_frame, text="Import from UG Sample Sheet", command=self.import_samples_csv).grid(row=0, column=4, padx=5)
        ttk.Button(manage_frame, text="Paste Samples (Ctrl+V)", command=lambda: self.paste_samples(None)).grid(row=0, column=5, padx=5)
    
    def create_buttons_section(self, parent):
        """
        Create the action buttons section (Export, etc.).
        
        Args:
            parent: Parent widget to attach this section to
        """
        button_frame = ttk.Frame(parent)
        button_frame.grid(row=3, column=0, sticky=(tk.E, tk.W))
        
        # Export button
        export_btn = ttk.Button(button_frame, text="Export Sample Sheet", command=self.export_sample_sheet)
        export_btn.pack(side=tk.RIGHT, padx=5)
        
        # Manage config button
        config_btn = ttk.Button(button_frame, text="Manage Config Files", command=self.open_config_folder)
        config_btn.pack(side=tk.RIGHT, padx=5)
    
    # ========================================================================
    # EVENT HANDLERS
    # ========================================================================
    
    def on_baseline_toggle(self):
        """Handle baseline_version checkbox toggle."""
        if self.baseline_enabled_var.get():
            self.baseline_version.grid()
        else:
            self.baseline_version.grid_remove()
    
    def on_cr0id_toggle(self):
        """Handle CR0ID checkbox toggle."""
        if self.cr0id_enabled_var.get():
            self.cr0id.grid()
        else:
            self.cr0id.grid_remove()
    
    def on_destination_toggle(self):
        """Handle destinationTag checkbox toggle."""
        if self.destination_enabled_var.get():
            self.dest_frame.grid()
        else:
            self.dest_frame.grid_remove()
    
    def on_destination_change(self, event=None):
        """Handle destinationTag dropdown selection change."""
        if self.destination_var.get() == "Custom":
            self.destination_custom.grid()  # Show custom entry
            self.destination_custom.focus()
        else:
            self.destination_custom.grid_remove()  # Hide custom entry
        self.update_destination_description()
    
    def update_destination_description(self):
        """Update the description label for destinationTag."""
        dest = self.destination_var.get()
        desc = self.data_manager.destination_descriptions.get(dest, "")
        self.destination_desc_label.config(text=desc)
    
    def on_application_change(self, event=None):
        """Handle application dropdown selection change."""
        if self.application_var.get() == "Custom (Enter manually)":
            self.application_custom.grid()  # Show custom entry
            self.application_custom.focus()
        else:
            self.application_custom.grid_remove()  # Hide custom entry
        self.update_application_description()

        # Update baseline version dropdown when app changes in SMDB mode
        if hasattr(self, 'smdb_enabled_var') and self.smdb_enabled_var.get():
            self._update_baseline_version_mode()

        # Auto-update application_type input field if it exists
        if hasattr(self, 'optional_widgets') and 'application_type' in self.optional_widgets:
            app_name = self.application_var.get()
            # Handle custom application entry
            if app_name == "Custom (Enter manually)":
                app_name = self.application_custom.get().strip()
            
            if app_name and app_name in self.data_manager.application_types:
                app_type = self.data_manager.application_types[app_name]
                self.optional_widgets['application_type']['var'].set(app_type)
            else:
                # Clear if no mapping exists
                self.optional_widgets['application_type']['var'].set('')
    
    def update_application_description(self):
        """Update the description label for application."""
        app = self.application_var.get()
        desc = self.data_manager.application_descriptions.get(app, "")
        self.application_desc_label.config(text=desc)

    # ------------------------------------------------------------------
    # SMDB applications helpers
    # ------------------------------------------------------------------

    def on_smdb_toggle(self):
        """Toggle between baseline and SMDB application lists."""
        use_smdb = self.smdb_enabled_var.get()

        if use_smdb and not self.data_manager.has_smdb_applications():
            messagebox.showwarning(
                "SMDB File Missing",
                "No SMDB applications.csv found.\n\n"
                "Please click 'Download Applications from SMDB' first.",
            )
            self.smdb_enabled_var.set(False)
            return

        # Reload applications with the appropriate source
        self.data_manager.load_applications(use_smdb=use_smdb)

        # Refresh the application dropdown
        self._refresh_application_dropdown()

        # Switch baseline_version between free-text and version dropdown
        self._update_baseline_version_mode()

        mode = "SMDB" if use_smdb else "Baseline"
        self.smdb_status_label.config(text=f"Switched to {mode} applications.")

    def on_smdb_download(self):
        """Open a dialog asking for credentials, then download in background."""
        dialog = tk.Toplevel(self.root)
        dialog.title("Download Applications from SMDB")
        dialog.geometry("480x260")
        dialog.transient(self.root)
        dialog.grab_set()

        # Centre the dialog
        dialog.update_idletasks()
        x = (dialog.winfo_screenwidth() // 2) - (dialog.winfo_width() // 2)
        y = (dialog.winfo_screenheight() // 2) - (dialog.winfo_height() // 2)
        dialog.geometry(f"+{x}+{y}")

        form = ttk.Frame(dialog, padding="20")
        form.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))

        ttk.Label(form, text="SMDB Base URL:").grid(row=0, column=0, sticky=tk.W, pady=5)
        url_entry = ttk.Entry(form, width=35)
        url_entry.insert(0, getattr(self, 'smdb_base_url', ''))
        url_entry.grid(row=0, column=1, pady=5, padx=(10, 0))

        ttk.Label(form, text="UMA Email:").grid(row=1, column=0, sticky=tk.W, pady=5)
        email_entry = ttk.Entry(form, width=35)
        email_entry.grid(row=1, column=1, pady=5, padx=(10, 0))

        ttk.Label(form, text="Password:").grid(row=2, column=0, sticky=tk.W, pady=5)
        pass_entry = ttk.Entry(form, width=35, show="*")
        pass_entry.grid(row=2, column=1, pady=5, padx=(10, 0))

        status_label = ttk.Label(form, text="", foreground="gray",
                                 font=('TkDefaultFont', 9, 'italic'))
        status_label.grid(row=4, column=0, columnspan=2, pady=(10, 0))

        def _do_download():
            email = email_entry.get().strip()
            password = pass_entry.get().strip()
            smdb_url = url_entry.get().strip()
            if not email or not password:
                status_label.config(text="Please enter both email and password.",
                                    foreground="red")
                return

            # Persist the base URL for next time
            if not smdb_url:
                status_label.config(text="Please enter the SMDB base URL.",
                                    foreground="red")
                return
            self.smdb_base_url = smdb_url

            output_path = self.data_manager.get_smdb_csv_path()
            status_label.config(text="Downloading\u2026 (this may take a minute)",
                                foreground="gray")
            dialog.update_idletasks()
            download_btn.config(state='disabled')

            def _worker():
                def _progress(msg):
                    # Schedule UI update on the main thread
                    self.root.after(0, lambda m=msg: status_label.config(text=m))

                success, message = download_applications(
                    email, password, output_path,
                    progress_callback=_progress,
                    base_url=self.smdb_base_url,
                )

                def _finish():
                    if success:
                        status_label.config(text=message, foreground="green")
                        self.smdb_status_label.config(
                            text="SMDB applications.csv downloaded successfully.")
                        # If the toggle is already on, reload
                        if self.smdb_enabled_var.get():
                            self.data_manager.load_applications(use_smdb=True)
                            self._refresh_application_dropdown()
                            self._update_baseline_version_mode()
                    else:
                        status_label.config(text=message, foreground="red")
                    download_btn.config(state='normal')

                self.root.after(0, _finish)

            threading.Thread(target=_worker, daemon=True).start()

        download_btn = ttk.Button(form, text="Download", command=_do_download)
        download_btn.grid(row=3, column=0, columnspan=2, pady=10)

    def _refresh_application_dropdown(self):
        """Refresh the application dropdown values after reloading data."""
        current = self.application_var.get()
        self.application_dropdown['values'] = self.data_manager.applications

        if current in self.data_manager.applications:
            self.application_var.set(current)
        elif self.data_manager.applications:
            default = ("WGS Native"
                       if "WGS Native" in self.data_manager.applications
                       else self.data_manager.applications[0])
            self.application_var.set(default)

        self.on_application_change()

    def _update_baseline_version_mode(self):
        """Switch baseline_version between free-text entry and version dropdown."""
        if self.smdb_enabled_var.get():
            # SMDB mode – populate with versions for the selected application
            app_name = self.application_var.get()
            if app_name == "Custom (Enter manually)":
                app_name = self.application_custom.get().strip()
            versions = self.data_manager.application_versions.get(app_name, [])
            self.baseline_version['values'] = versions
            self.baseline_version['state'] = 'readonly'
            # Pre-select current value if still valid, otherwise clear
            if self.baseline_version_var.get() not in versions:
                self.baseline_version_var.set(versions[0] if versions else '')
        else:
            # Baseline mode – free-text entry
            self.baseline_version['values'] = []
            self.baseline_version['state'] = 'normal'
    
    def on_barcode_change(self, event=None):
        """Auto-fill barcode sequence when barcode number is selected."""
        barcode_num = self.barcode_var.get()
        if barcode_num in self.data_manager.barcodes:
            sequence = self.data_manager.barcodes[barcode_num]
            self.barcode_sequence_entry.delete(0, tk.END)
            self.barcode_sequence_entry.insert(0, sequence)
            
            # If Custom is selected, enable sequence entry
            if barcode_num == "Custom":
                self.barcode_sequence_entry.config(state='normal')
                self.barcode_sequence_entry.focus()
            else:
                self.barcode_sequence_entry.config(state='normal')
    
    # ========================================================================
    # SAMPLE MANAGEMENT METHODS
    # ========================================================================
    
    def validate_sample_id(self, sample_id):
        """
        Validate Sample_ID: no spaces or special characters except - and _.
        
        Args:
            sample_id: The sample ID to validate
            
        Returns:
            True if valid, False otherwise
        """
        # Check for valid characters (alphanumeric, -, _)
        pattern = r'^[a-zA-Z0-9_-]+$'
        return bool(re.match(pattern, sample_id))
    
    def add_sample(self):
        """Add a sample to the table."""
        # Get values from main GUI
        sample_id = self.sample_id_entry.get().strip()
        library_name = self.library_name_entry.get().strip()
        barcode_num = self.barcode_var.get()
        barcode_seq = self.barcode_sequence_entry.get().strip()
        
        # Validate inputs
        if not sample_id:
            messagebox.showwarning("Validation Error", "Sample_ID is required.")
            return
        
        if not self.validate_sample_id(sample_id):
            messagebox.showwarning("Validation Error", 
                                 "Sample_ID can only contain letters, numbers, hyphens (-), and underscores (_).")
            return
        
        if not library_name:
            messagebox.showwarning("Validation Error", "Library_name is required.")
            return
        
        if not barcode_num:
            messagebox.showwarning("Validation Error", "Index_Barcode_Num is required.")
            return
        
        if not barcode_seq:
            messagebox.showwarning("Validation Error", "Index_Barcode_Sequence is required.")
            return
        
        # Build sample data
        sample_data = {
            'Sample_ID': sample_id,
            'Library_name': library_name,
            'Index_Barcode_Num': barcode_num,
            'Index_Barcode_Sequence': barcode_seq
        }
        
        values = ['\u2610', sample_id, library_name, barcode_num, barcode_seq]
        
        # Get optional column values from main GUI
        for col in self.optional_columns:
            if col['name'] in self.optional_widgets:
                widget_info = self.optional_widgets[col['name']]
                if widget_info['type'] == 'dropdown':
                    val = widget_info['var'].get()
                elif widget_info['type'] == 'checkbox':
                    val = 'TRUE' if widget_info['var'].get() else ''
                else:  # text
                    val = widget_info['widget'].get().strip()
                
                sample_data[col['name']] = val
                values.append(val)
        
        # Add to tree
        self.samples_tree.insert('', tk.END, values=tuple(values))
        
        # Store in samples list
        self.samples.append(sample_data)
        
        # Check for duplicates and highlight
        self.check_duplicates()
        
        # Clear input fields (keep barcode selection for quick sequential entry)
        self.sample_id_entry.delete(0, tk.END)
        self.library_name_entry.delete(0, tk.END)
        
        # Clear optional column inputs (except application_type — keep its value)
        for col_name, widget_info in self.optional_widgets.items():
            if col_name == 'application_type':
                continue  # Preserve application_type between adds
            if widget_info['type'] == 'dropdown':
                widget_info['var'].set('')
            elif widget_info['type'] == 'checkbox':
                widget_info['var'].set(False)
            else:  # text
                widget_info['widget'].delete(0, tk.END)
        
        # Focus back to Sample_ID for quick entry
        self.sample_id_entry.focus()
    
    def _setup_autocomplete(self, combobox, all_values):
        """
        Make a combobox typeable with a custom autocomplete popup.
        A floating Listbox appears below the combobox showing filtered matches
        while the combobox entry retains focus for uninterrupted typing.
        """
        combobox.configure(state='normal')
        combobox._ac_all_values = list(all_values)
        combobox._ac_popup = None

        def _show_popup(filtered):
            """Show or update the autocomplete popup listbox."""
            popup = combobox._ac_popup
            if popup is not None and popup.winfo_exists():
                lb = popup._listbox
                lb.delete(0, tk.END)
                for item in filtered:
                    lb.insert(tk.END, item)
                return

            # Create a new popup
            popup = tk.Toplevel(combobox)
            popup.wm_overrideredirect(True)  # No title bar
            popup.wm_attributes('-topmost', True)
            combobox._ac_popup = popup

            lb = tk.Listbox(popup, height=min(10, len(filtered)), width=40,
                            selectmode=tk.SINGLE, activestyle='dotbox')
            lb.pack(fill=tk.BOTH, expand=True)
            popup._listbox = lb

            for item in filtered:
                lb.insert(tk.END, item)

            # Position below the combobox
            _reposition_popup()

            def _on_lb_click(e):
                sel = lb.curselection()
                if sel:
                    value = lb.get(sel[0])
                    combobox.set(value)
                    combobox.event_generate('<<ComboboxSelected>>')
                    _hide_popup()
                    combobox.icursor(tk.END)
                    combobox.focus_set()

            lb.bind('<ButtonRelease-1>', _on_lb_click)

        def _reposition_popup():
            """Position the popup below the combobox."""
            popup = combobox._ac_popup
            if popup is None or not popup.winfo_exists():
                return
            try:
                x = combobox.winfo_rootx()
                y = combobox.winfo_rooty() + combobox.winfo_height()
                w = combobox.winfo_width()
                popup.wm_geometry(f"{w}x{min(200, len(combobox._ac_all_values) * 20)}+{x}+{y}")
            except Exception:
                pass

        def _hide_popup():
            """Destroy the autocomplete popup."""
            popup = combobox._ac_popup
            if popup is not None:
                try:
                    popup.destroy()
                except Exception:
                    pass
                combobox._ac_popup = None

        def _on_key(event):
            if event.keysym in ('Shift_L', 'Shift_R', 'Control_L', 'Control_R',
                                'Alt_L', 'Alt_R', 'Caps_Lock'):
                return
            if event.keysym == 'Escape':
                _hide_popup()
                return
            if event.keysym == 'Return':
                # If popup is open and has a selection, use it
                popup = combobox._ac_popup
                if popup and popup.winfo_exists():
                    lb = popup._listbox
                    sel = lb.curselection()
                    if sel:
                        combobox.set(lb.get(sel[0]))
                        combobox.event_generate('<<ComboboxSelected>>')
                    _hide_popup()
                return
            if event.keysym == 'Down':
                popup = combobox._ac_popup
                if popup and popup.winfo_exists():
                    lb = popup._listbox
                    sel = lb.curselection()
                    if sel:
                        next_idx = min(sel[0] + 1, lb.size() - 1)
                        lb.selection_clear(0, tk.END)
                        lb.selection_set(next_idx)
                        lb.see(next_idx)
                    elif lb.size() > 0:
                        lb.selection_set(0)
                        lb.see(0)
                    return
                # If no popup, show unfiltered
                _show_popup(combobox._ac_all_values)
                return
            if event.keysym == 'Up':
                popup = combobox._ac_popup
                if popup and popup.winfo_exists():
                    lb = popup._listbox
                    sel = lb.curselection()
                    if sel:
                        prev_idx = max(sel[0] - 1, 0)
                        lb.selection_clear(0, tk.END)
                        lb.selection_set(prev_idx)
                        lb.see(prev_idx)
                return
            if event.keysym == 'Tab':
                _hide_popup()
                return

            # Filter and show popup
            typed = combobox.get()
            if not typed.strip():
                filtered = combobox._ac_all_values
            else:
                filtered = [v for v in combobox._ac_all_values if typed.strip().lower() in v.lower()]
                if not filtered:
                    filtered = combobox._ac_all_values

            combobox['values'] = filtered
            _show_popup(filtered)

        def _on_select(event):
            """Reset values list when a selection is made via the built-in dropdown."""
            combobox['values'] = combobox._ac_all_values
            _hide_popup()

        def _on_focus_out(event):
            # Delay to allow listbox click to register
            combobox.after(200, _check_focus_for_popup)

        def _check_focus_for_popup():
            try:
                focused = combobox.focus_get()
                popup = combobox._ac_popup
                if popup and popup.winfo_exists():
                    # If focus went to the popup's listbox, keep it open
                    if focused and str(focused).startswith(str(popup)):
                        return
                _hide_popup()
            except Exception:
                _hide_popup()

        combobox.bind('<KeyRelease>', _on_key)
        combobox.bind('<<ComboboxSelected>>', _on_select, add='+')
        combobox.bind('<FocusOut>', _on_focus_out)

    def _on_tree_button_press(self, event):
        """Handle single click - toggle checkbox if clicking Select column, dismiss editor otherwise."""
        # If an inline editor exists, check if the click is on it
        if self._inline_editor is not None:
            try:
                if self._inline_editor.winfo_exists():
                    ex = self._inline_editor.winfo_rootx()
                    ey = self._inline_editor.winfo_rooty()
                    ew = self._inline_editor.winfo_width()
                    eh = self._inline_editor.winfo_height()
                    abs_x = event.x_root
                    abs_y = event.y_root
                    if ex <= abs_x <= ex + ew and ey <= abs_y <= ey + eh:
                        return  # Click is on the editor, let it through
            except Exception:
                pass
            self._destroy_inline_editor()

        region = self.samples_tree.identify_region(event.x, event.y)
        if region == 'cell':
            column_id = self.samples_tree.identify_column(event.x)
            if column_id == '#1':  # Select column
                item = self.samples_tree.identify_row(event.y)
                if item:
                    self._toggle_check(item)
                return "break"
        self.samples_tree.focus_set()

    def _toggle_check(self, item):
        """Toggle the checkbox for a treeview item."""
        values = list(self.samples_tree.item(item)['values'])
        if str(values[0]) == '\u2611':
            values[0] = '\u2610'
        else:
            values[0] = '\u2611'
        self.samples_tree.item(item, values=tuple(values))

    def _get_checked_items(self):
        """Return list of treeview item IDs that are checked."""
        checked = []
        for item in self.samples_tree.get_children():
            values = self.samples_tree.item(item)['values']
            if values and str(values[0]) == '\u2611':
                checked.append(item)
        return checked

    def _select_all_samples(self):
        """Check all sample checkboxes."""
        for item in self.samples_tree.get_children():
            values = list(self.samples_tree.item(item)['values'])
            values[0] = '\u2611'
            self.samples_tree.item(item, values=tuple(values))

    def _deselect_all_samples(self):
        """Uncheck all sample checkboxes."""
        for item in self.samples_tree.get_children():
            values = list(self.samples_tree.item(item)['values'])
            values[0] = '\u2610'
            self.samples_tree.item(item, values=tuple(values))
    
    def _on_tree_double_click(self, event):
        """Handle double-click on treeview cell to start inline editing."""
        # Identify the clicked region
        region = self.samples_tree.identify_region(event.x, event.y)
        if region != 'cell':
            return
        
        # Cancel any existing inline editor
        self._cancel_inline_edit()
        
        # Identify column and row
        column_id = self.samples_tree.identify_column(event.x)  # e.g. '#1'
        item = self.samples_tree.identify_row(event.y)
        if not item or not column_id:
            return
        
        col_index = int(column_id.replace('#', '')) - 1
        columns = list(self.samples_tree['columns'])
        
        if col_index < 0 or col_index >= len(columns):
            return
        
        col_name = columns[col_index]
        
        # Skip the Select checkbox column
        if col_name == 'Select':
            return
        
        # Check if this is a base column (not editable in multi-select mode)
        base_columns = ['Sample_ID', 'Library_name', 'Index_Barcode_Num', 'Index_Barcode_Sequence']
        is_base_column = col_name in base_columns
        
        # Use checked items for multi-edit
        checked_items = self._get_checked_items()
        if item in checked_items:
            selected_items = checked_items
        else:
            selected_items = [item]
        
        is_multi_select = len(selected_items) > 1
        
        # Block multi-edit on base columns
        if is_multi_select and is_base_column:
            messagebox.showinfo("Multi-Edit",
                f"'{col_name}' cannot be bulk-edited because each row must have unique values.\n\n"
                "Multi-edit is only available for optional columns.")
            return
        
        # Get cell bounding box
        bbox = self.samples_tree.bbox(item, column_id)
        if not bbox:
            return
        
        x, y, width, height = bbox
        current_values = list(self.samples_tree.item(item)['values'])
        current_value = str(current_values[col_index]) if col_index < len(current_values) else ''
        
        # Determine editor type based on column
        editor_type = 'entry'  # default
        options = None
        
        if col_name == 'Index_Barcode_Num':
            editor_type = 'combobox'
            options = list(self.data_manager.barcodes.keys())
        else:
            # Check optional columns for type
            for col in self.optional_columns:
                if col['name'] == col_name:
                    if col['type'] == 'dropdown':
                        editor_type = 'combobox'
                        options = col['options'] or []
                    elif col['type'] == 'checkbox':
                        editor_type = 'checkbox'
                    break
        
        if editor_type == 'checkbox':
            # Toggle immediately — no widget needed
            new_value = '' if current_value == 'TRUE' else 'TRUE'
            # Apply to all selected items if multi-select on optional column
            target_items = selected_items if (is_multi_select and not is_base_column) else [item]
            for target in target_items:
                vals = list(self.samples_tree.item(target)['values'])
                if col_index < len(vals):
                    vals[col_index] = new_value
                    self.samples_tree.item(target, values=tuple(vals))
                    self._sync_sample_data(target, col_index, new_value)
            return "break"
        
        # Create the inline editor widget
        if editor_type == 'combobox':
            var = tk.StringVar(value=current_value)
            editor = ttk.Combobox(self.samples_tree, textvariable=var, values=options)
            self._setup_autocomplete(editor, options)
            
            def on_combo_select(e):
                new_val = var.get()
                if new_val not in options:
                    return  # Ignore typed values not in options
                # Determine target items
                target_items = selected_items if (is_multi_select and not is_base_column) else [item]
                
                for target in target_items:
                    t_values = list(self.samples_tree.item(target)['values'])
                    
                    # Auto-fill barcode sequence if barcode num changed (single edit only)
                    if col_name == 'Index_Barcode_Num' and new_val in self.data_manager.barcodes:
                        seq_col_idx = columns.index('Index_Barcode_Sequence') if 'Index_Barcode_Sequence' in columns else -1
                        if seq_col_idx >= 0:
                            t_values[seq_col_idx] = self.data_manager.barcodes[new_val]
                            self._sync_sample_data(target, seq_col_idx, t_values[seq_col_idx])
                    
                    t_values[col_index] = new_val
                    self.samples_tree.item(target, values=tuple(t_values))
                    self._sync_sample_data(target, col_index, new_val)
                
                self._destroy_inline_editor()
                self.check_duplicates()
            
            def on_combo_return(e):
                typed = var.get().strip()
                if typed in options:
                    on_combo_select(e)
                # Ignore Enter if typed value isn't a valid option
            
            editor.bind('<<ComboboxSelected>>', on_combo_select)
            editor.bind('<Return>', on_combo_return)
        else:
            editor = ttk.Entry(self.samples_tree)
            editor.insert(0, current_value)
            editor.select_range(0, tk.END)
            
            def on_entry_confirm(e=None):
                new_val = editor.get().strip()
                # Validate Sample_ID
                if col_name == 'Sample_ID' and new_val and not self.validate_sample_id(new_val):
                    messagebox.showwarning("Validation Error",
                        "Sample_ID can only contain letters, numbers, hyphens (-), and underscores (_).")
                    return
                
                # Determine target items
                target_items = selected_items if (is_multi_select and not is_base_column) else [item]
                
                for target in target_items:
                    t_values = list(self.samples_tree.item(target)['values'])
                    t_values[col_index] = new_val
                    self.samples_tree.item(target, values=tuple(t_values))
                    self._sync_sample_data(target, col_index, new_val)
                
                self._destroy_inline_editor()
                self.check_duplicates()
            
            editor.bind('<Return>', on_entry_confirm)
            editor.bind('<FocusOut>', on_entry_confirm)
            editor.bind('<Tab>', lambda e: (on_entry_confirm(), self._edit_next_cell(item, col_index)))
        
        editor.place(x=x, y=y, width=width, height=height)
        editor.focus_set()
        
        self._inline_editor = editor
        return "break"
    
    def _sync_sample_data(self, item, col_index, new_value):
        """Sync a cell edit back to the self.samples list."""
        item_index = self.samples_tree.index(item)
        if item_index >= len(self.samples):
            return
        
        columns = list(self.samples_tree['columns'])
        col_name = columns[col_index]
        if col_name == 'Select':
            return  # Don't sync checkbox state to sample data
        self.samples[item_index][col_name] = new_value
    
    def _edit_next_cell(self, item, col_index):
        """Move inline editor to the next cell (Tab key)."""
        columns = list(self.samples_tree['columns'])
        next_col = col_index + 1
        
        if next_col >= len(columns):
            # Move to first data column (skip Select) of next row
            next_items = self.samples_tree.get_children()
            current_idx = list(next_items).index(item)
            if current_idx + 1 < len(next_items):
                next_item = next_items[current_idx + 1]
                next_col = 1  # Skip Select column
                bbox = self.samples_tree.bbox(next_item, f'#{next_col + 1}')
                if bbox:
                    # Simulate double-click on the next cell
                    self.root.after(50, lambda: self._start_inline_edit(next_item, next_col))
            return
        
        self.root.after(50, lambda: self._start_inline_edit(item, next_col))
    
    def _start_inline_edit(self, item, col_index):
        """Programmatically start inline edit on a specific cell."""
        column_id = f'#{col_index + 1}'
        bbox = self.samples_tree.bbox(item, column_id)
        if not bbox:
            return
        x, y, w, h = bbox
        
        # Create a synthetic event
        class FakeEvent:
            pass
        evt = FakeEvent()
        evt.x = x + 5
        evt.y = y + 5
        self._on_tree_double_click(evt)
    
    def _cancel_inline_edit(self, event=None):
        """Cancel and destroy any active inline editor."""
        self._destroy_inline_editor()
    
    def _destroy_inline_editor(self):
        """Destroy the current inline editor widget."""
        if self._inline_editor is not None:
            try:
                self._inline_editor.destroy()
            except Exception:
                pass
            self._inline_editor = None

    def _on_root_click(self, event):
        """Dismiss inline editor when clicking outside of it."""
        if self._inline_editor is None:
            return
        try:
            if not self._inline_editor.winfo_exists():
                self._inline_editor = None
                return
            # Check if click is on the editor widget itself
            widget = event.widget
            if widget is self._inline_editor:
                return
            # Check if click is on a child/popup of the editor (e.g. combobox dropdown)
            try:
                if str(widget).startswith(str(self._inline_editor)):
                    return
            except Exception:
                pass
            # Check by coordinates (handles combobox popdown which is a toplevel)
            ex = self._inline_editor.winfo_rootx()
            ey = self._inline_editor.winfo_rooty()
            ew = self._inline_editor.winfo_width()
            eh = self._inline_editor.winfo_height()
            if ex <= event.x_root <= ex + ew and ey <= event.y_root <= ey + eh:
                return
            self._destroy_inline_editor()
        except Exception:
            self._destroy_inline_editor()
    
    def remove_sample(self):
        """Remove checked samples from the table."""
        selected_items = self._get_checked_items()
        if not selected_items:
            messagebox.showwarning("No Selection", "Please check the samples you want to remove.")
            return
        
        for item in selected_items:
            # Get the index
            index = self.samples_tree.index(item)
            # Remove from tree
            self.samples_tree.delete(item)
            # Remove from samples list
            if index < len(self.samples):
                self.samples.pop(index)
        
        # Check for duplicates after removal
        self.check_duplicates()
    
    def clear_all_samples(self):
        """Clear all samples from the table."""
        if self.samples:
            confirm = messagebox.askyesno("Confirm", "Are you sure you want to clear all samples?")
            if confirm:
                self.samples_tree.delete(*self.samples_tree.get_children())
                self.samples.clear()
    
    def paste_samples(self, event=None):
        """
        Paste samples from clipboard. Supports multi-cell paste from Excel/spreadsheet.
        Expected format: tab-separated columns, newline-separated rows.
        Columns should be: Sample_ID, Library_name, Index_Barcode_Num, Index_Barcode_Sequence [+ optional columns]
        """
        try:
            # Get clipboard data
            clipboard_data = self.root.clipboard_get()
            
            if not clipboard_data:
                return
            
            # Parse clipboard data (tab-separated values, newline-separated rows)
            rows = clipboard_data.strip().split('\n')
            added_count = 0
            skipped_count = 0
            
            for row in rows:
                # Split by tab (Excel/spreadsheet format) or comma (CSV format)
                if '\t' in row:
                    values = row.split('\t')
                else:
                    values = row.split(',')
                
                # Clean values
                values = [v.strip() for v in values]
                
                # Need at least Sample_ID and Library_name
                if len(values) < 2:
                    skipped_count += 1
                    continue
                
                # Extract base fields (handle different column counts)
                sample_id = values[0] if len(values) > 0 else ''
                library_name = values[1] if len(values) > 1 else ''
                barcode_num = values[2] if len(values) > 2 else ''
                barcode_seq = values[3] if len(values) > 3 else ''
                
                # Skip if Sample_ID is empty
                if not sample_id:
                    skipped_count += 1
                    continue
                
                # Validate Sample_ID
                if not self.validate_sample_id(sample_id):
                    skipped_count += 1
                    print(f"Skipping invalid Sample_ID: {sample_id}")
                    continue
                
                # If barcode_num is provided but sequence is not, try to auto-fill
                if barcode_num and not barcode_seq:
                    if barcode_num in self.data_manager.barcodes:
                        barcode_seq = self.data_manager.barcodes[barcode_num]
                
                # Build sample data
                sample_data = {
                    'Sample_ID': sample_id,
                    'Library_name': library_name,
                    'Index_Barcode_Num': barcode_num,
                    'Index_Barcode_Sequence': barcode_seq
                }
                
                tree_values = ['\u2610', sample_id, library_name, barcode_num, barcode_seq]
                
                # Extract optional column values
                for idx, col in enumerate(self.optional_columns):
                    col_value = values[4 + idx] if (4 + idx) < len(values) else ''
                    
                    # Auto-populate application_type from Global section if missing
                    if col['name'] == 'application_type' and not col_value:
                        current_app = self.application_var.get()
                        if current_app == "Custom (Enter manually)":
                            current_app = self.application_custom.get().strip()
                        
                        if current_app and current_app in self.data_manager.application_types:
                            col_value = self.data_manager.application_types[current_app]
                    
                    sample_data[col['name']] = col_value
                    tree_values.append(col_value)
                
                # Add to tree
                self.samples_tree.insert('', tk.END, values=tuple(tree_values))
                
                # Store in samples list
                self.samples.append(sample_data)
                
                added_count += 1
            
            # Check for duplicates and highlight
            self.check_duplicates()
            
            # Show result
            if added_count > 0:
                msg = f"Successfully pasted {added_count} sample(s)."
                if skipped_count > 0:
                    msg += f"\n{skipped_count} row(s) skipped due to validation errors."
                messagebox.showinfo("Paste Complete", msg)
            elif skipped_count > 0:
                messagebox.showwarning("Paste Failed", f"All {skipped_count} row(s) were skipped due to validation errors.")
        
        except tk.TclError:
            # Clipboard is empty or contains non-text data
            messagebox.showwarning("Paste Error", "No valid text data found in clipboard.")
        except Exception as e:
            messagebox.showerror("Paste Error", f"Error pasting data: {str(e)}")
    
    def import_samples_csv(self):
        """Import samples from a CSV file."""
        filename = filedialog.askopenfilename(
            title="Select CSV file to import",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")]
        )
        
        if not filename:
            return
        
        try:
            with open(filename, 'r', newline='', encoding='utf-8') as f:
                lines = f.readlines()
            
            # First pass: find all section positions (order-independent)
            global_start_idx = None
            samples_start_idx = None
            
            for idx, line in enumerate(lines):
                stripped = line.strip()
                if stripped.startswith('[Global]'):
                    global_start_idx = idx + 1
                elif stripped.startswith('[Samples]'):
                    samples_start_idx = idx + 1
            
            # Parse [Global] section if found
            global_data = {}
            if global_start_idx is not None:
                for j in range(global_start_idx, len(lines)):
                    stripped = lines[j].strip()
                    if not stripped or stripped.startswith('['):
                        break
                    # First non-empty line is headers, next is values
                    header_row = list(csv.reader([lines[j]]))[0]
                    if j + 1 < len(lines) and not lines[j + 1].strip().startswith('['):
                        value_row = list(csv.reader([lines[j + 1]]))[0]
                        for k, header in enumerate(header_row):
                            if header and k < len(value_row):
                                global_data[header] = value_row[k]
                    break
            
            # Populate Global section fields if found
            if 'application' in global_data:
                app_value = global_data['application']
                if app_value in self.data_manager.applications:
                    self.application_var.set(app_value)
                else:
                    self.application_var.set("Custom (Enter manually)")
                    self.application_custom.delete(0, tk.END)
                    self.application_custom.insert(0, app_value)
                self.on_application_change(None)
            
            if 'destinationTag' in global_data:
                self.destination_enabled_var.set(True)
                self.on_destination_toggle()
                dest_value = global_data['destinationTag']
                if dest_value in self.data_manager.destinations:
                    self.destination_var.set(dest_value)
                else:
                    self.destination_var.set("Custom (Enter manually)")
                    self.destination_custom.delete(0, tk.END)
                    self.destination_custom.insert(0, dest_value)
                self.on_destination_change(None)
            
            if 'baseline_version' in global_data:
                self.baseline_enabled_var.set(True)
                self.on_baseline_toggle()
                self.baseline_version_var.set(global_data['baseline_version'])
            
            if 'CR0ID' in global_data:
                self.cr0id_enabled_var.set(True)
                self.on_cr0id_toggle()
                self.cr0id.delete(0, tk.END)
                self.cr0id.insert(0, global_data['CR0ID'])
            
            if 'output_signature' in global_data:
                if global_data['output_signature'].strip().lower() == 'enable':
                    self.md5_enabled_var.set(True)
            
            # Parse samples section
            imported_count = 0
            
            if samples_start_idx is not None:
                # Collect sample lines, stopping at the next section header
                sample_lines = []
                for i in range(samples_start_idx, len(lines)):
                    stripped = lines[i].strip()
                    if stripped.startswith('['):
                        break  # Stop at next section (e.g., [Global])
                    if stripped:
                        sample_lines.append(lines[i])
                
                if sample_lines:
                    reader = csv.DictReader(sample_lines)
                    
                    # Auto-detect and add optional columns from CSV
                    csv_headers = reader.fieldnames if reader.fieldnames else []
                    base_columns = ['Sample_ID', 'Library_name', 'Index_Barcode_Num', 'Index_Barcode_Sequence']
                    existing_optional_names = [col['name'] for col in self.optional_columns]
                    
                    for header in csv_headers:
                        if header not in base_columns and header not in existing_optional_names:
                            # Auto-add this optional column
                            if header == 'application_type':
                                self.add_application_type_column()
                            elif header == 'sample_by_barcode':
                                self.add_sample_by_barcode_column()
                            else:
                                # Add as custom text column
                                new_column = {
                                    'name': header,
                                    'type': 'text',
                                    'options': None
                                }
                                self.optional_columns.append(new_column)
                                self.update_columns_display()
                                self.rebuild_samples_tree()
                    
                    for row in reader:
                        # Try to get sample fields (flexible mapping)
                        sample_id = row.get('Sample_ID', '').strip()
                        library_name = row.get('Library_name', '').strip()
                        barcode_num = row.get('Index_Barcode_Num', '').strip()
                        barcode_seq = row.get('Index_Barcode_Sequence', '').strip()
                        
                        # Skip empty rows or rows without Sample_ID
                        if not sample_id:
                            continue
                        
                        # Validate Sample_ID
                        if not self.validate_sample_id(sample_id):
                            print(f"Skipping invalid Sample_ID: {sample_id}")
                            continue
                        
                        # Build sample data
                        sample_data = {
                            'Sample_ID': sample_id,
                            'Library_name': library_name,
                            'Index_Barcode_Num': barcode_num,
                            'Index_Barcode_Sequence': barcode_seq
                        }
                        
                        tree_values = ['\u2610', sample_id, library_name, barcode_num, barcode_seq]
                        
                        # Get optional column values from CSV
                        for col in self.optional_columns:
                            col_value = row.get(col['name'], '').strip()
                            
                            # Auto-populate application_type from Global section if missing
                            if col['name'] == 'application_type' and not col_value:
                                current_app = self.application_var.get()
                                if current_app == "Custom (Enter manually)":
                                    current_app = self.application_custom.get().strip()
                                
                                if current_app and current_app in self.data_manager.application_types:
                                    col_value = self.data_manager.application_types[current_app]
                            
                            sample_data[col['name']] = col_value
                            tree_values.append(col_value)
                        
                        # Add to tree (with available data)
                        self.samples_tree.insert('', tk.END, values=tuple(tree_values))
                        
                        # Store in samples list
                        self.samples.append(sample_data)
                        
                        imported_count += 1
                
                # Check for duplicates and highlight
                self.check_duplicates()
                
                messagebox.showinfo("Import Complete", f"Successfully imported {imported_count} samples from [Samples] section.")
            else:
                messagebox.showwarning("Import Warning", "Could not find [Samples] section in CSV file.")
        
        except Exception as e:
            import traceback
            error_details = traceback.format_exc()
            print(error_details)  # Print to console for debugging
            messagebox.showerror("Import Error", f"Error importing CSV: {str(e)}")
    
    # ========================================================================
    # DUPLICATE DETECTION METHODS
    # ========================================================================
    
    def get_duplicates(self):
        """
        Find duplicate Sample_IDs and Index_Barcode_Nums.
        
        Returns:
            dict: Dictionary with 'sample_id_duplicates' and 'barcode_duplicates' lists
        """
        sample_ids = {}
        barcodes = {}
        
        # Count occurrences (values[0] is Select checkbox, skip it)
        for item in self.samples_tree.get_children():
            values = self.samples_tree.item(item)['values']
            sample_id = values[1]
            barcode_num = values[3]
            
            # Track Sample_IDs
            if sample_id:
                sample_ids[sample_id] = sample_ids.get(sample_id, 0) + 1
            
            # Track Barcodes (skip empty barcodes)
            if barcode_num:
                barcodes[barcode_num] = barcodes.get(barcode_num, 0) + 1
        
        # Find duplicates
        sample_id_duplicates = [sid for sid, count in sample_ids.items() if count > 1]
        barcode_duplicates = [bc for bc, count in barcodes.items() if count > 1]
        
        return {
            'sample_id_duplicates': sample_id_duplicates,
            'barcode_duplicates': barcode_duplicates
        }
    
    def check_duplicates(self):
        """
        Check for duplicates and highlight them in red.
        """
        duplicate_info = self.get_duplicates()
        
        # Clear all duplicate tags first
        for item in self.samples_tree.get_children():
            self.samples_tree.item(item, tags=())
        
        # Apply duplicate tags (values[0] is Select checkbox, skip it)
        for item in self.samples_tree.get_children():
            values = self.samples_tree.item(item)['values']
            sample_id = values[1]
            barcode_num = values[3]
            
            # Check if this row has duplicates
            is_duplicate = False
            if sample_id in duplicate_info['sample_id_duplicates']:
                is_duplicate = True
            if barcode_num in duplicate_info['barcode_duplicates']:
                is_duplicate = True
            
            # Apply tag if duplicate
            if is_duplicate:
                self.samples_tree.item(item, tags=('duplicate',))
    
    # ========================================================================
    # EXPORT METHODS
    # ========================================================================
    
    def export_sample_sheet(self):
        """Export the complete sample sheet to a CSV file."""
        # Validate that we have samples
        if not self.samples:
            messagebox.showwarning("No Samples", "Please add at least one sample before exporting.")
            return
        
        # Check for duplicates before export
        duplicate_info = self.get_duplicates()
        if duplicate_info['sample_id_duplicates'] or duplicate_info['barcode_duplicates']:
            error_msg = "Cannot export: Duplicates detected!\n\n"
            if duplicate_info['sample_id_duplicates']:
                error_msg += "Duplicate Sample_IDs:\n"
                for sample_id in duplicate_info['sample_id_duplicates']:
                    error_msg += f"  - {sample_id}\n"
            if duplicate_info['barcode_duplicates']:
                error_msg += "\nDuplicate Barcodes:\n"
                for barcode in duplicate_info['barcode_duplicates']:
                    error_msg += f"  - {barcode}\n"
            error_msg += "\nPlease fix duplicates before exporting."
            messagebox.showerror("Export Error", error_msg)
            return
        
        # Get save filename
        filename = filedialog.asksaveasfilename(
            title="Save Sample Sheet",
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")]
        )
        
        if not filename:
            return
        
        try:
            with open(filename, 'w', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                
                # Write [Global] section - column format
                # Get values
                if self.destination_var.get() == "Custom":
                    dest_value = self.destination_custom.get().strip()
                else:
                    dest_value = self.destination_var.get()
                
                if self.application_var.get() == "Custom (Enter manually)":
                    app_value = self.application_custom.get().strip()
                else:
                    app_value = self.application_var.get()
                
                cr0id_value = self.cr0id.get().strip()
                baseline_value = self.baseline_version.get().strip()
                
                # Build header and value rows dynamically
                global_headers = []
                global_values = []
                
                # Only include destinationTag if enabled
                if self.destination_enabled_var.get():
                    global_headers.append("destinationTag")
                    global_values.append(dest_value)
                
                global_headers.append("application")
                global_values.append(app_value)
                
                # Add baseline_version if enabled and provided
                if self.baseline_enabled_var.get() and baseline_value:
                    global_headers.append("baseline_version")
                    global_values.append(baseline_value)
                
                # Add CR0ID if enabled and provided
                if self.cr0id_enabled_var.get() and cr0id_value:
                    global_headers.append("CR0ID")
                    global_values.append(cr0id_value)
                
                # Add output_signature if MD5 checksum is enabled
                if self.md5_enabled_var.get():
                    global_headers.append("output_signature")
                    global_values.append("enable")
                
                # Write [Global] section header with field names
                writer.writerow(["[Global]"] + [""] * (len(global_headers) - 1))
                writer.writerow(global_headers + [""])
                writer.writerow(global_values + [""])
                
                # Write [Samples] section
                # Build dynamic column headers
                sample_headers = ["Sample_ID", "Library_name", "Index_Barcode_Num", "Index_Barcode_Sequence"]
                for col in self.optional_columns:
                    sample_headers.append(col['name'])
                
                # Pad the [Samples] header row
                writer.writerow(["[Samples]"] + [""] * (len(sample_headers) - 1))
                writer.writerow(sample_headers)
                
                # Write all samples
                for sample in self.samples:
                    row_data = [
                        sample['Sample_ID'],
                        sample['Library_name'],
                        sample['Index_Barcode_Num'],
                        sample['Index_Barcode_Sequence']
                    ]
                    
                    # Add optional column values
                    for col in self.optional_columns:
                        row_data.append(sample.get(col['name'], ''))
                    
                    writer.writerow(row_data)
            
            messagebox.showinfo("Export Complete", f"Sample sheet saved to:\n{filename}")
        
        except Exception as e:
            messagebox.showerror("Export Error", f"Error exporting sample sheet: {str(e)}")
    
    # ========================================================================
    # UTILITY METHODS
    # ========================================================================
    
    def update_columns_display(self):
        """Update the display of active optional columns."""
        # Clear existing widgets
        for widget in self.columns_display_frame.winfo_children():
            widget.destroy()
        
        if not self.optional_columns:
            ttk.Label(self.columns_display_frame, text="No optional columns added", 
                     foreground="gray", font=('TkDefaultFont', 9, 'italic')).grid(row=0, column=0)
            return
        
        ttk.Label(self.columns_display_frame, text="Active columns:", 
                 font=('TkDefaultFont', 9, 'bold')).grid(row=0, column=0, sticky=tk.W)
        
        for idx, col in enumerate(self.optional_columns):
            col_text = f"{col['name']} ({col['type']})"
            ttk.Label(self.columns_display_frame, text=col_text).grid(row=idx+1, column=0, sticky=tk.W, padx=(20, 0))
            ttk.Button(self.columns_display_frame, text="Remove", 
                      command=lambda c=col: self.remove_column(c)).grid(row=idx+1, column=1, padx=5)
    
    def add_application_type_column(self):
        """Add the application_type optional column."""
        # Check if already added
        if any(col['name'] == 'application_type' for col in self.optional_columns):
            messagebox.showinfo("Column Exists", "application_type column is already added.")
            return
        
        self.optional_columns.append({
            'name': 'application_type',
            'type': 'dropdown',
            'options': self.data_manager.application_type_options
        })
        
        # Don't auto-fill existing samples - just add the column structure
        # Existing samples will show blank, new samples will auto-populate
        
        self.update_columns_display()
        self.rebuild_samples_tree()
    
    def add_sample_by_barcode_column(self):
        """Add the sample_by_barcode optional column."""
        # Check if already added
        if any(col['name'] == 'sample_by_barcode' for col in self.optional_columns):
            messagebox.showinfo("Column Exists", "sample_by_barcode column is already added.")
            return
        
        self.optional_columns.append({
            'name': 'sample_by_barcode',
            'type': 'checkbox',
            'options': None
        })
        
        self.update_columns_display()
        self.rebuild_samples_tree()
    
    def add_custom_column(self):
        """Add a custom column with user-defined name and type."""
        dialog = tk.Toplevel(self.root)
        dialog.title("Add Custom Column")
        dialog.geometry("450x220")
        dialog.transient(self.root)
        dialog.grab_set()
        
        # Center dialog
        dialog.update_idletasks()
        x = (dialog.winfo_screenwidth() // 2) - (dialog.winfo_width() // 2)
        y = (dialog.winfo_screenheight() // 2) - (dialog.winfo_height() // 2)
        dialog.geometry(f"+{x}+{y}")
        
        form_frame = ttk.Frame(dialog, padding="20")
        form_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        ttk.Label(form_frame, text="Column Name:").grid(row=0, column=0, sticky=tk.W, pady=5)
        name_entry = ttk.Entry(form_frame, width=30)
        name_entry.grid(row=0, column=1, pady=5, padx=(10, 0))
        
        ttk.Label(form_frame, text="Column Type:").grid(row=1, column=0, sticky=tk.W, pady=5)
        type_var = tk.StringVar(value="text")
        type_dropdown = ttk.Combobox(form_frame, textvariable=type_var,
                                     values=["text", "dropdown", "checkbox"], width=27, state='readonly')
        type_dropdown.grid(row=1, column=1, pady=5, padx=(10, 0))
        
        ttk.Label(form_frame, text="Options (for dropdown, comma-separated):").grid(row=2, column=0, columnspan=2, sticky=tk.W, pady=5)
        options_entry = ttk.Entry(form_frame, width=40)
        options_entry.grid(row=3, column=0, columnspan=2, pady=5)
        
        def save_custom_column():
            name = name_entry.get().strip()
            col_type = type_var.get()
            options_text = options_entry.get().strip()
            
            if not name:
                messagebox.showwarning("Validation Error", "Column name is required.")
                return
            
            # Check if column already exists
            if any(col['name'] == name for col in self.optional_columns):
                messagebox.showwarning("Column Exists", f"Column '{name}' already exists.")
                return
            
            # Parse options
            options = None
            if col_type == "dropdown" and options_text:
                options = [opt.strip() for opt in options_text.split(',')]
            
            self.optional_columns.append({
                'name': name,
                'type': col_type,
                'options': options
            })
            
            self.update_columns_display()
            self.rebuild_samples_tree()
            dialog.destroy()
        
        button_frame = ttk.Frame(dialog, padding="10")
        button_frame.grid(row=1, column=0, sticky=(tk.E, tk.W))
        
        ttk.Button(button_frame, text="Add", command=save_custom_column).pack(side=tk.RIGHT, padx=5)
        ttk.Button(button_frame, text="Cancel", command=dialog.destroy).pack(side=tk.RIGHT, padx=5)
    
    def remove_column(self, column):
        """Remove an optional column."""
        confirm = messagebox.askyesno("Confirm Removal", 
                                      f"Remove column '{column['name']}'?\nThis will clear data for this column from all samples.")
        if not confirm:
            return
        
        # Remove from optional columns list
        self.optional_columns = [col for col in self.optional_columns if col['name'] != column['name']]
        
        # Remove from all samples
        for sample in self.samples:
            if column['name'] in sample:
                del sample[column['name']]
        
        self.update_columns_display()
        self.rebuild_samples_tree()
    
    def rebuild_samples_tree(self):
        """Rebuild the samples tree with updated columns."""
        # Rebuild input fields to include/exclude optional columns
        self.create_sample_input_fields()
        
        # Save current samples
        current_samples = self.samples.copy()
        
        # Clear tree
        self.samples_tree.delete(*self.samples_tree.get_children())
        
        # Update columns
        base_columns = ("Sample_ID", "Library_name", "Index_Barcode_Num", "Index_Barcode_Sequence")
        optional_column_names = tuple(col['name'] for col in self.optional_columns)
        all_columns = ("Select",) + base_columns + optional_column_names
        
        # Reconfigure treeview
        self.samples_tree.configure(columns=all_columns)
        
        # Set column headings
        self.samples_tree.heading("Select", text="\u2713")
        self.samples_tree.column("Select", width=40, anchor=tk.CENTER, stretch=False)
        for col in all_columns[1:]:  # Skip "Select"
            self.samples_tree.heading(col, text=col)
            self.samples_tree.column(col, width=150)
        
        # Re-add samples with updated column structure
        for sample in current_samples:
            values = [
                '\u2610',
                sample.get('Sample_ID', ''),
                sample.get('Library_name', ''),
                sample.get('Index_Barcode_Num', ''),
                sample.get('Index_Barcode_Sequence', '')
            ]
            # Add optional column values
            for col_name in optional_column_names:
                values.append(sample.get(col_name, ''))
            
            self.samples_tree.insert('', tk.END, values=tuple(values))
        
        # Recheck duplicates
        self.check_duplicates()
    
    def open_config_folder(self):
        """Open the configuration folder in file explorer."""
        config_path = os.path.abspath(self.data_manager.config_dir)
        
        # Ensure folder exists
        if not os.path.exists(config_path):
            try:
                os.makedirs(config_path)
            except Exception as e:
                messagebox.showerror("Error", f"Could not create config folder:\n{e}")
                return
        
        # Open in file explorer (cross-platform)
        try:
            system = platform.system()
            if system == "Windows":
                os.startfile(config_path)
            elif system == "Darwin":  # macOS
                subprocess.run(["open", config_path])
            else:  # Linux and others
                subprocess.run(["xdg-open", config_path])
        except Exception as e:
            messagebox.showinfo("Config Location", 
                              f"Config folder location:\n{config_path}\n\nCould not open automatically: {e}")
    
    # ========================================================================
    # SETTINGS PERSISTENCE
    # ========================================================================
    
    def _settings_path(self):
        """Return the path to the settings JSON file."""
        return os.path.join(self.data_manager.config_dir, "settings.json")
    
    def load_settings(self):
        """Load saved toggle states from settings file."""
        path = self._settings_path()
        if not os.path.exists(path):
            return
        
        try:
            with open(path, 'r', encoding='utf-8') as f:
                settings = json.load(f)
            
            # Restore toggle states
            if 'destination_enabled' in settings:
                self.destination_enabled_var.set(settings['destination_enabled'])
                self.on_destination_toggle()
            
            if 'baseline_enabled' in settings:
                self.baseline_enabled_var.set(settings['baseline_enabled'])
                self.on_baseline_toggle()
            
            if 'cr0id_enabled' in settings:
                self.cr0id_enabled_var.set(settings['cr0id_enabled'])
                self.on_cr0id_toggle()
            
            if 'md5_enabled' in settings:
                self.md5_enabled_var.set(settings['md5_enabled'])

            # Restore SMDB toggle (must happen before application restore)
            if settings.get('smdb_enabled', False):
                self.smdb_enabled_var.set(True)
                self.on_smdb_toggle()
            
            # Restore field values
            if 'destination' in settings:
                self.destination_var.set(settings['destination'])
                self.on_destination_change()
            
            if 'destination_custom' in settings and settings.get('destination') == 'Custom':
                self.destination_custom.delete(0, tk.END)
                self.destination_custom.insert(0, settings['destination_custom'])
            
            if 'application' in settings:
                self.application_var.set(settings['application'])
                self.on_application_change()
            
            if 'application_custom' in settings and settings.get('application') == 'Custom (Enter manually)':
                self.application_custom.delete(0, tk.END)
                self.application_custom.insert(0, settings['application_custom'])
            
            if 'smdb_base_url' in settings:
                self.smdb_base_url = settings['smdb_base_url']
            else:
                self.smdb_base_url = ''

            if 'baseline_version' in settings:
                self.baseline_version_var.set(settings['baseline_version'])
            
            if 'cr0id' in settings:
                self.cr0id.delete(0, tk.END)
                self.cr0id.insert(0, settings['cr0id'])
            
            # Restore optional sample columns
            if 'optional_columns' in settings:
                for col_def in settings['optional_columns']:
                    name = col_def.get('name', '')
                    col_type = col_def.get('type', 'text')
                    options = col_def.get('options', None)
                    
                    # Skip if already exists
                    if any(c['name'] == name for c in self.optional_columns):
                        continue
                    
                    if name == 'application_type':
                        self.add_application_type_column()
                    elif name == 'sample_by_barcode':
                        self.add_sample_by_barcode_column()
                    else:
                        self.optional_columns.append({
                            'name': name,
                            'type': col_type,
                            'options': options
                        })
                        self.update_columns_display()
                        self.rebuild_samples_tree()
            
        except Exception:
            pass  # Silently ignore corrupted settings
    
    def save_settings(self):
        """Save current toggle states to settings file."""
        # Serialize optional columns (excluding non-serializable options for built-in types)
        saved_columns = []
        for col in self.optional_columns:
            saved_columns.append({
                'name': col['name'],
                'type': col['type'],
                'options': col['options'] if isinstance(col.get('options'), list) else None
            })
        
        settings = {
            'destination_enabled': self.destination_enabled_var.get(),
            'baseline_enabled': self.baseline_enabled_var.get(),
            'cr0id_enabled': self.cr0id_enabled_var.get(),
            'md5_enabled': self.md5_enabled_var.get(),
            'smdb_enabled': self.smdb_enabled_var.get(),
            'destination': self.destination_var.get(),
            'destination_custom': self.destination_custom.get().strip(),
            'application': self.application_var.get(),
            'application_custom': self.application_custom.get().strip(),
            'baseline_version': self.baseline_version_var.get().strip(),
            'smdb_base_url': getattr(self, 'smdb_base_url', ''),
            'cr0id': self.cr0id.get().strip(),
            'optional_columns': saved_columns,
        }
        
        try:
            with open(self._settings_path(), 'w', encoding='utf-8') as f:
                json.dump(settings, f, indent=2)
        except Exception:
            pass  # Silently ignore save errors
    
    def on_close(self):
        """Handle window close — save settings and exit."""
        self.save_settings()
        self.root.destroy()


def main():
    """Initialize and run the application."""
    root = tk.Tk()
    app = SampleSheetGenerator(root)
    root.mainloop()
