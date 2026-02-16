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
import os
import re
import platform
import subprocess

from .data_manager import DataManager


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
        
        # Build the GUI
        self.create_widgets()
    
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
        global_frame.columnconfigure(1, weight=1)
        
        # destinationTag field
        ttk.Label(global_frame, text="destinationTag:").grid(row=0, column=0, sticky=tk.W, pady=5)
        
        # Frame to hold dropdown and custom entry
        dest_frame = ttk.Frame(global_frame)
        dest_frame.grid(row=0, column=1, sticky=(tk.W, tk.E), pady=5, padx=(5, 0))
        dest_frame.columnconfigure(1, weight=1)
        
        self.destination_var = tk.StringVar(value="ultima")
        self.destination_dropdown = ttk.Combobox(dest_frame, textvariable=self.destination_var, 
                                                 values=self.data_manager.destinations, width=20, state='readonly')
        self.destination_dropdown.grid(row=0, column=0, sticky=tk.W)
        self.destination_dropdown.bind('<<ComboboxSelected>>', self.on_destination_change)
        
        # Custom entry for destinationTag (hidden by default)
        self.destination_custom = ttk.Entry(dest_frame, width=30)
        self.destination_custom.grid(row=0, column=1, sticky=(tk.W, tk.E), padx=(5, 0))
        self.destination_custom.grid_remove()  # Hide initially
        
        # Description label for destinationTag
        self.destination_desc_label = ttk.Label(global_frame, text="", foreground="gray", font=('TkDefaultFont', 9, 'italic'))
        self.destination_desc_label.grid(row=0, column=2, sticky=tk.W, padx=(10, 0))
        
        # Set initial description
        self.update_destination_description()
        
        # application field
        ttk.Label(global_frame, text="application:").grid(row=1, column=0, sticky=tk.W, pady=5)
        
        app_frame = ttk.Frame(global_frame)
        app_frame.grid(row=1, column=1, sticky=(tk.W, tk.E), pady=5, padx=(5, 0))
        app_frame.columnconfigure(1, weight=1)
        
        self.application_var = tk.StringVar()
        self.application_dropdown = ttk.Combobox(app_frame, textvariable=self.application_var,
                                                 values=self.data_manager.applications, width=30, state='readonly')
        self.application_dropdown.grid(row=0, column=0, sticky=tk.W)
        self.application_dropdown.bind('<<ComboboxSelected>>', self.on_application_change)
        
        # Custom entry for application (hidden by default)
        self.application_custom = ttk.Entry(app_frame, width=40)
        self.application_custom.grid(row=0, column=1, sticky=(tk.W, tk.E), padx=(5, 0))
        self.application_custom.grid_remove()  # Hide initially
        
        # Description label for application
        self.application_desc_label = ttk.Label(global_frame, text="", foreground="gray", font=('TkDefaultFont', 9, 'italic'))
        self.application_desc_label.grid(row=1, column=2, sticky=tk.W, padx=(10, 0))
        
        # baseline_version field
        ttk.Label(global_frame, text="baseline_version (optional):").grid(row=2, column=0, sticky=tk.W, pady=5)
        self.baseline_version = ttk.Entry(global_frame, width=30)
        self.baseline_version.insert(0, "")  # Default value
        self.baseline_version.grid(row=2, column=1, sticky=tk.W, pady=5, padx=(5, 0))
        
        # CR0ID field
        ttk.Label(global_frame, text="CR0ID (optional):").grid(row=3, column=0, sticky=tk.W, pady=5)
        self.cr0id = ttk.Entry(global_frame, width=30)
        self.cr0id.grid(row=3, column=1, sticky=tk.W, pady=5, padx=(5, 0))
    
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
        columns = ("Sample_ID", "Library_name", "Index_Barcode_Num", "Index_Barcode_Sequence")
        self.samples_tree = ttk.Treeview(tree_frame, columns=columns, show='headings', height=15)
        
        # Define column headings
        for col in columns:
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
        # Bind double-click event to edit sample
        self.samples_tree.bind('<Double-Button-1>', self.edit_sample)
        
        # Buttons for managing samples
        manage_frame = ttk.Frame(self.samples_frame)
        manage_frame.grid(row=2, column=0, sticky=tk.W, pady=(10, 0))
        
        ttk.Button(manage_frame, text="Edit Selected", command=lambda: self.edit_sample(None)).grid(row=0, column=0, padx=(0, 5))
        ttk.Button(manage_frame, text="Remove Selected", command=self.remove_sample).grid(row=0, column=1, padx=5)
        ttk.Button(manage_frame, text="Clear All", command=self.clear_all_samples).grid(row=0, column=2, padx=5)
        ttk.Button(manage_frame, text="Import from CSV", command=self.import_samples_csv).grid(row=0, column=3, padx=5)
        ttk.Button(manage_frame, text="Paste Samples (Ctrl+V)", command=lambda: self.paste_samples(None)).grid(row=0, column=4, padx=5)
    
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
        
        values = [sample_id, library_name, barcode_num, barcode_seq]
        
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
        
        # Clear input fields
        self.sample_id_entry.delete(0, tk.END)
        self.library_name_entry.delete(0, tk.END)
        self.barcode_var.set('')
        self.barcode_sequence_entry.delete(0, tk.END)
        
        # Clear optional column inputs
        for col_name, widget_info in self.optional_widgets.items():
            if widget_info['type'] == 'dropdown':
                widget_info['var'].set('')
            elif widget_info['type'] == 'checkbox':
                widget_info['var'].set(False)
            else:  # text
                widget_info['widget'].delete(0, tk.END)
        
        # Focus back to Sample_ID for quick entry
        self.sample_id_entry.focus()
    
    def edit_sample(self, event=None):
        """Edit the selected sample in a popup dialog."""
        selected_items = self.samples_tree.selection()
        if not selected_items:
            messagebox.showwarning("No Selection", "Please select a sample to edit.")
            return
        
        # Get the first selected item
        item = selected_items[0]
        item_index = self.samples_tree.index(item)
        current_values = self.samples_tree.item(item)['values']
        
        # Create edit dialog
        edit_dialog = tk.Toplevel(self.root)
        edit_dialog.title("Edit Sample")
        edit_dialog.geometry("550x600")
        edit_dialog.transient(self.root)
        edit_dialog.grab_set()
        
        # Center the dialog
        edit_dialog.update_idletasks()
        x = (edit_dialog.winfo_screenwidth() // 2) - (edit_dialog.winfo_width() // 2)
        y = (edit_dialog.winfo_screenheight() // 2) - (edit_dialog.winfo_height() // 2)
        edit_dialog.geometry(f"+{x}+{y}")
        
        # Create scrollable form
        canvas = tk.Canvas(edit_dialog)
        scrollbar = ttk.Scrollbar(edit_dialog, orient="vertical", command=canvas.yview)
        scrollable_frame = ttk.Frame(canvas)
        
        scrollable_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        
        canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        
        form_frame = ttk.Frame(scrollable_frame, padding="20")
        form_frame.grid(row=0, column=0, sticky=(tk.W, tk.E))
        
        # Store widget references
        widgets = {}
        row = 0
        
        # Sample_ID
        ttk.Label(form_frame, text="Sample_ID:").grid(row=row, column=0, sticky=tk.W, pady=5)
        sample_id_edit = ttk.Entry(form_frame, width=40)
        sample_id_edit.insert(0, current_values[0])
        sample_id_edit.grid(row=row, column=1, sticky=(tk.W, tk.E), pady=5, padx=(10, 0))
        widgets['Sample_ID'] = sample_id_edit
        row += 1
        
        # Library_name
        ttk.Label(form_frame, text="Library_name:").grid(row=row, column=0, sticky=tk.W, pady=5)
        library_name_edit = ttk.Entry(form_frame, width=40)
        library_name_edit.insert(0, current_values[1])
        library_name_edit.grid(row=row, column=1, sticky=(tk.W, tk.E), pady=5, padx=(10, 0))
        widgets['Library_name'] = library_name_edit
        row += 1
        
        # Index_Barcode_Num
        ttk.Label(form_frame, text="Index_Barcode_Num:").grid(row=row, column=0, sticky=tk.W, pady=5)
        barcode_edit_var = tk.StringVar(value=current_values[2])
        barcode_options = list(self.data_manager.barcodes.keys())
        barcode_edit_dropdown = ttk.Combobox(form_frame, textvariable=barcode_edit_var,
                                            values=barcode_options, width=37, state='readonly')
        barcode_edit_dropdown.grid(row=row, column=1, sticky=(tk.W, tk.E), pady=5, padx=(10, 0))
        widgets['Index_Barcode_Num_var'] = barcode_edit_var
        widgets['Index_Barcode_Num'] = barcode_edit_dropdown
        row += 1
        
        # Index_Barcode_Sequence
        ttk.Label(form_frame, text="Index_Barcode_Sequence:").grid(row=row, column=0, sticky=tk.W, pady=5)
        barcode_seq_edit = ttk.Entry(form_frame, width=40)
        barcode_seq_edit.insert(0, current_values[3])
        barcode_seq_edit.grid(row=row, column=1, sticky=(tk.W, tk.E), pady=5, padx=(10, 0))
        widgets['Index_Barcode_Sequence'] = barcode_seq_edit
        row += 1
        
        # Auto-update sequence when barcode changes
        def on_barcode_edit_change(event=None):
            barcode_num = barcode_edit_var.get()
            if barcode_num in self.data_manager.barcodes:
                sequence = self.data_manager.barcodes[barcode_num]
                barcode_seq_edit.delete(0, tk.END)
                barcode_seq_edit.insert(0, sequence)
        
        barcode_edit_dropdown.bind('<<ComboboxSelected>>', on_barcode_edit_change)
        
        # Add optional columns
        for idx, col in enumerate(self.optional_columns):
            col_value = current_values[4 + idx] if (4 + idx) < len(current_values) else ''
            
            ttk.Label(form_frame, text=f"{col['name']}:").grid(row=row, column=0, sticky=tk.W, pady=5)
            
            if col['type'] == 'dropdown':
                var = tk.StringVar(value=col_value)
                widget = ttk.Combobox(form_frame, textvariable=var,
                                     values=col['options'], width=37, state='readonly')
                widgets[f"{col['name']}_var"] = var
            
            elif col['type'] == 'checkbox':
                var = tk.BooleanVar(value=(col_value == 'TRUE'))
                widget = ttk.Checkbutton(form_frame, variable=var)
                widgets[f"{col['name']}_var"] = var
            
            else:  # text
                widget = ttk.Entry(form_frame, width=40)
                widget.insert(0, col_value)
            
            widget.grid(row=row, column=1, sticky=(tk.W, tk.E), pady=5, padx=(10, 0))
            widgets[col['name']] = widget
            row += 1
        
        # Configure grid weights
        form_frame.columnconfigure(1, weight=1)
        
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        
        # Buttons
        button_frame = ttk.Frame(edit_dialog, padding="10")
        button_frame.pack(side="bottom", fill="x")
        
        def save_changes():
            # Get new values
            new_sample_id = sample_id_edit.get().strip()
            new_library_name = library_name_edit.get().strip()
            new_barcode_num = barcode_edit_var.get()
            new_barcode_seq = barcode_seq_edit.get().strip()
            
            # Validate
            if not new_sample_id:
                messagebox.showwarning("Validation Error", "Sample_ID is required.")
                return
            
            if not self.validate_sample_id(new_sample_id):
                messagebox.showwarning("Validation Error",
                                     "Sample_ID can only contain letters, numbers, hyphens (-), and underscores (_).")
                return
            
            if not new_library_name:
                messagebox.showwarning("Validation Error", "Library_name is required.")
                return
            
            if not new_barcode_num:
                messagebox.showwarning("Validation Error", "Index_Barcode_Num is required.")
                return
            
            if not new_barcode_seq:
                messagebox.showwarning("Validation Error", "Index_Barcode_Sequence is required.")
                return
            
            # Build new values
            new_values = [new_sample_id, new_library_name, new_barcode_num, new_barcode_seq]
            new_sample_data = {
                'Sample_ID': new_sample_id,
                'Library_name': new_library_name,
                'Index_Barcode_Num': new_barcode_num,
                'Index_Barcode_Sequence': new_barcode_seq
            }
            
            # Get optional column values
            for col in self.optional_columns:
                if col['type'] == 'dropdown':
                    val = widgets[f"{col['name']}_var"].get()
                elif col['type'] == 'checkbox':
                    val = 'TRUE' if widgets[f"{col['name']}_var"].get() else ''
                else:
                    val = widgets[col['name']].get().strip()
                
                new_sample_data[col['name']] = val
                new_values.append(val)
            
            # Update treeview
            self.samples_tree.item(item, values=tuple(new_values))
            
            # Update samples list
            if item_index < len(self.samples):
                self.samples[item_index] = new_sample_data
            
            # Check for duplicates and highlight
            self.check_duplicates()
            
            # Close dialog
            edit_dialog.destroy()
        
        def cancel_edit():
            edit_dialog.destroy()
        
        ttk.Button(button_frame, text="Save", command=save_changes).pack(side=tk.RIGHT, padx=5)
        ttk.Button(button_frame, text="Cancel", command=cancel_edit).pack(side=tk.RIGHT, padx=5)
    
    def remove_sample(self):
        """Remove selected sample from the table."""
        selected_items = self.samples_tree.selection()
        if not selected_items:
            messagebox.showwarning("No Selection", "Please select a sample to remove.")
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
                
                tree_values = [sample_id, library_name, barcode_num, barcode_seq]
                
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
            
            # Parse the file to find [Global] and [Samples] sections
            global_data = {}
            samples_start_idx = None
            
            for idx, line in enumerate(lines):
                stripped = line.strip()
                
                # Check for [Global] section
                if stripped.startswith('[Global]'):
                    # Read next non-empty lines for global data
                    # Format: headers on one line, values on the next
                    for j in range(idx + 1, min(idx + 10, len(lines))):
                        if lines[j].strip() and not lines[j].strip().startswith('['):
                            # Parse as CSV
                            header_row = list(csv.reader([lines[j]]))[0]
                            # Get values from next line
                            if j + 1 < len(lines):
                                value_row = list(csv.reader([lines[j + 1]]))[0]
                                for k, header in enumerate(header_row):
                                    if header and k < len(value_row):
                                        global_data[header] = value_row[k]
                            break
                
                # Check for [Samples] section
                if stripped.startswith('[Samples]'):
                    samples_start_idx = idx + 1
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
                dest_value = global_data['destinationTag']
                if dest_value in self.data_manager.destinations:
                    self.destination_var.set(dest_value)
                else:
                    self.destination_var.set("Custom (Enter manually)")
                    self.destination_custom.delete(0, tk.END)
                    self.destination_custom.insert(0, dest_value)
                self.on_destination_change(None)
            
            if 'CR0ID' in global_data:
                self.cr0id.delete(0, tk.END)
                self.cr0id.insert(0, global_data['CR0ID'])
            
            # Parse samples section
            imported_count = 0
            
            if samples_start_idx is not None:
                # Find the header row (first non-empty row after [Samples])
                header_idx = None
                for i in range(samples_start_idx, len(lines)):
                    if lines[i].strip():
                        header_idx = i
                        break
                
                if header_idx is not None:
                    # Parse CSV from samples section
                    sample_lines = lines[header_idx:]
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
                        
                        tree_values = [sample_id, library_name, barcode_num, barcode_seq]
                        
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
        
        # Count occurrences
        for item in self.samples_tree.get_children():
            values = self.samples_tree.item(item)['values']
            sample_id = values[0]
            barcode_num = values[2]
            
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
        
        # Apply duplicate tags
        for item in self.samples_tree.get_children():
            values = self.samples_tree.item(item)['values']
            sample_id = values[0]
            barcode_num = values[2]
            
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
                global_headers = ["destinationTag", "application"]
                global_values = [dest_value, app_value]
                
                # Add baseline_version if provided
                if baseline_value:
                    global_headers.append("baseline_version")
                    global_values.append(baseline_value)
                
                # Add CR0ID if provided
                if cr0id_value:
                    global_headers.append("CR0ID")
                    global_values.append(cr0id_value)
                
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
        all_columns = base_columns + optional_column_names
        
        # Reconfigure treeview
        self.samples_tree.configure(columns=all_columns)
        
        # Set column headings
        for col in all_columns:
            self.samples_tree.heading(col, text=col)
            self.samples_tree.column(col, width=150)
        
        # Re-add samples with updated column structure
        for sample in current_samples:
            values = [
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


def main():
    """Initialize and run the application."""
    root = tk.Tk()
    app = SampleSheetGenerator(root)
    root.mainloop()
