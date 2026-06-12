"""
Samples Section Panel
=====================
The [Samples] section — input fields for adding samples, the Treeview
table, and management buttons (select/deselect/remove/clear/import/paste).
"""

import logging
import tkinter as tk
from tkinter import ttk, messagebox, filedialog

logger = logging.getLogger(__name__)

from ..widgets.autocomplete_combobox import AutocompleteCombobox
from ..services.sample_service import (
    validate_sample_id, validate_library_name, build_sample_data, find_duplicates,
    find_invalid_characters,
)
from ..services.io_service import parse_import_csv, parse_clipboard, normalize_barcode_num
from ..constants import (
    COL_SELECT, COL_SAMPLE_ID, COL_LIBRARY_NAME,
    COL_BARCODE_NUM, COL_BARCODE_SEQ, CORE_COLUMNS,
    COL_APP_TYPE, CHECK_OFF,
)
from .inline_edit import InlineEditManager


class SamplesSection(ttk.LabelFrame):
    """
    Encapsulates the [Samples] table, input row, and management buttons.

    Args:
        master: Parent widget.
        data_manager: ``DataManager`` instance.
        get_optional_columns: ``callable() -> list[dict]``.
        get_current_application: ``callable() -> str`` (app name).
        on_global_import: ``callable(global_data)`` — invoked when a CSV
            import contains [Global] data that should be applied to the
            GlobalSection panel.
        on_columns_detected: ``callable(extra_columns: list[str])`` —
            invoked when an import CSV contains optional column headers
            not yet added.
        on_enable_internal_mode: ``callable()`` — invoked when internal
            barcode mode should be enabled (e.g., when internal barcodes
            are detected during paste/import).
    """

    def __init__(self, master, data_manager, *,
                 get_optional_columns,
                 get_current_application,
                 on_global_import=None,
                 on_columns_detected=None,
                 on_enable_internal_mode=None,
                 **kwargs):
        super().__init__(master, text="[Samples] Section - Sample Data",
                         padding="10", **kwargs)
        self.data_manager = data_manager
        self._get_optional_columns = get_optional_columns
        self._get_current_application = get_current_application
        self._on_global_import = on_global_import
        self._on_columns_detected = on_columns_detected
        self._on_enable_internal_mode = on_enable_internal_mode

        self.samples = []  # backing list of sample dicts

        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        # Build subwidgets
        self._build_input_fields()
        self._build_tree()
        self._build_manage_buttons()
        self._build_status_bar()

        # Inline-edit manager
        self._inline_mgr = InlineEditManager(
            data_manager,
            get_optional_columns=self._get_optional_columns,
            get_samples=lambda: self.samples,
            on_edit_complete=self.check_duplicates,
        )

    def bind_root(self, root):
        """Call once after the root Tk window is available."""
        self._root = root
        self._inline_mgr.bind_tree(self.samples_tree, root)
        self.samples_tree.bind('<Control-v>', self.paste_samples)
        # Undo / Redo key bindings
        root.bind('<Control-z>', self._on_undo)
        root.bind('<Control-y>', self._on_redo)

    # ==================================================================
    # Widget construction
    # ==================================================================

    def _set_treeview_rowheight(self):
        """Configure Treeview row height."""
        style = ttk.Style()
        style.configure("Treeview", rowheight=24)

    def _build_input_fields(self):
        """Create (or rebuild) the sample input row."""
        if hasattr(self, '_input_frame'):
            self._input_frame.destroy()

        self._input_frame = ttk.Frame(self)
        self._input_frame.grid(row=0, column=0, sticky='we', pady=(0, 10))

        self.optional_widgets = {}
        row, col = 0, 0

        # --- Base fields ---
        ttk.Label(self._input_frame, text="Sample_ID:").grid(
            row=row, column=col, sticky=tk.W, padx=(0, 5)); col += 1
        self.sample_id_entry = ttk.Entry(self._input_frame, width=20)
        self.sample_id_entry.grid(row=row, column=col, padx=5); col += 1

        ttk.Label(self._input_frame, text="Library_name:").grid(
            row=row, column=col, sticky=tk.W, padx=(10, 5)); col += 1
        self.library_name_entry = ttk.Entry(self._input_frame, width=20)
        self.library_name_entry.grid(row=row, column=col, padx=5); col += 1

        ttk.Label(self._input_frame, text="Index_Barcode:").grid(
            row=row, column=col, sticky=tk.W, padx=(10, 5)); col += 1
        self.barcode_var = tk.StringVar()
        barcode_opts = list(self.data_manager.get_active_barcodes().keys())
        logger.info(f"_build_input_fields: internal_mode={self.data_manager.internal_mode}, first 3 barcodes={barcode_opts[:3]}")
        self.barcode_dropdown = AutocompleteCombobox(
            self._input_frame, values=barcode_opts, width=18)
        self.barcode_dropdown.configure(textvariable=self.barcode_var)
        self.barcode_dropdown.grid(row=row, column=col, padx=5)
        self.barcode_dropdown.bind('<<ComboboxSelected>>',
                                   self._on_barcode_change)
        col += 1

        ttk.Label(self._input_frame, text="Sequence:").grid(
            row=row, column=col, sticky=tk.W, padx=(10, 5)); col += 1
        self.barcode_sequence_entry = ttk.Entry(self._input_frame, width=20,
                                                 state='readonly')
        self.barcode_sequence_entry.grid(row=row, column=col, padx=5); col += 1

        # --- Optional column inputs ---
        opt_cols = self._get_optional_columns()
        if opt_cols:
            row += 1; col = 0
            for oc in opt_cols:
                if col >= 6:
                    row += 1; col = 0
                ttk.Label(self._input_frame, text=f"{oc['name']}:").grid(
                    row=row, column=col, sticky=tk.W,
                    padx=(10 if col else 0, 5))
                col += 1

                if oc['type'] == 'dropdown':
                    var = tk.StringVar()
                    w = AutocompleteCombobox(
                        self._input_frame, values=oc['options'] or [],
                        width=18)
                    w.configure(textvariable=var)
                    self.optional_widgets[oc['name']] = {
                        'widget': w, 'var': var, 'type': 'dropdown'}
                    # Pre-fill application_type
                    if oc['name'] == COL_APP_TYPE:
                        app = self._get_current_application()
                        if app in self.data_manager.application_types:
                            var.set(self.data_manager.application_types[app])
                elif oc['type'] == 'checkbox':
                    var = tk.BooleanVar()
                    w = ttk.Checkbutton(self._input_frame, variable=var)
                    self.optional_widgets[oc['name']] = {
                        'widget': w, 'var': var, 'type': 'checkbox'}
                else:
                    w = ttk.Entry(self._input_frame, width=20)
                    self.optional_widgets[oc['name']] = {
                        'widget': w, 'var': None, 'type': 'text'}
                w.grid(row=row, column=col, padx=5)
                col += 1

        # --- Add button ---
        row += 1
        ttk.Button(self._input_frame, text="Add Sample",
                   command=self.add_sample).grid(
                       row=row, column=0, columnspan=2, pady=(10, 0),
                       sticky=tk.W)

    def _build_tree(self):
        """Create the Treeview table with scrollbar and resize grip."""
        self._set_treeview_rowheight()
        
        # Container frame for tree + scrollbar
        self._tree_frame = ttk.Frame(self)
        self._tree_frame.grid(row=1, column=0, sticky='nsew')
        self._tree_frame.columnconfigure(0, weight=1)
        self._tree_frame.rowconfigure(0, weight=1)

        # Base columns — always present. Optional columns are added later via rebuild().
        columns = (COL_SELECT,) + CORE_COLUMNS
        self._tree_height = 15  # Default number of visible rows
        self.samples_tree = ttk.Treeview(
            self._tree_frame, columns=columns, show='headings',
            height=self._tree_height, selectmode='none')  # selectmode='none': we use checkboxes instead

        # Checkbox column  (✓)
        self.samples_tree.heading(COL_SELECT, text="\u2713")
        self.samples_tree.column(COL_SELECT, width=40, anchor=tk.CENTER,
                                 stretch=False)
        # Data columns
        for c in columns[1:]:
            self.samples_tree.heading(c, text=c)
            self.samples_tree.column(c, width=200)

        # Duplicate rows get a red background
        self.samples_tree.tag_configure(
            'duplicate', background='#ffcccc', foreground='#cc0000')
        # Invalid character rows get an orange background
        self.samples_tree.tag_configure(
            'invalid', background='#ffe6cc')

        sb = ttk.Scrollbar(self._tree_frame, orient=tk.VERTICAL,
                           command=self.samples_tree.yview)
        self.samples_tree.configure(yscroll=sb.set)

        self.samples_tree.grid(row=0, column=0, sticky='nsew')
        sb.grid(row=0, column=1, sticky='ns')
        
        # Resize grip at the bottom of the tree
        self._build_resize_grip()
    
    def _build_resize_grip(self):
        """Create a resize grip below the treeview for vertical resizing."""
        grip_frame = tk.Frame(self, height=8, bg='#cccccc', cursor='sb_v_double_arrow')
        grip_frame.grid(row=2, column=0, sticky='ew')
        
        # Add visual indicator - horizontal line with dots
        grip_label = tk.Label(grip_frame, text='⋯ ⋯ ⋯', bg='#cccccc', fg='#666666', 
                              font=('Arial', 6), cursor='sb_v_double_arrow')
        grip_label.pack(expand=True)
        
        # Bind resize events
        self._resize_start_y = None
        self._resize_start_height = None
        
        for widget in (grip_frame, grip_label):
            widget.bind('<ButtonPress-1>', self._start_tree_resize)
            widget.bind('<B1-Motion>', self._do_tree_resize)
            widget.bind('<ButtonRelease-1>', self._end_tree_resize)
        
        # Store reference
        self._resize_grip_frame = grip_frame
    
    def _start_tree_resize(self, event):
        """Begin resizing - record starting position and height."""
        self._resize_start_y = event.y_root
        self._resize_start_height = self._tree_height
    
    def _do_tree_resize(self, event):
        """Handle drag motion - update treeview row count."""
        if self._resize_start_y is not None:
            delta_y = event.y_root - self._resize_start_y
            # Each row is approximately 24px (rowheight)
            row_delta = delta_y // 24
            new_height = max(5, self._resize_start_height + row_delta)  # Minimum 5 rows
            if new_height != self._tree_height:
                self._tree_height = new_height
                self.samples_tree.configure(height=self._tree_height)
    
    def _end_tree_resize(self, event):
        """Finish resizing - notify for settings save."""
        self._resize_start_y = None
        self._resize_start_height = None
        # Settings will be saved when app closes
    
    def get_tree_height(self):
        """Return current treeview height (number of visible rows)."""
        return self._tree_height
    
    def set_tree_height(self, height):
        """Set treeview height (number of visible rows)."""
        if height and height >= 5:
            self._tree_height = height
            self.samples_tree.configure(height=self._tree_height)

    def _build_manage_buttons(self):
        """Row of management buttons below the tree."""
        mf = ttk.Frame(self)
        mf.grid(row=3, column=0, sticky='ew', pady=(10, 0))

        ttk.Button(mf, text="Select All",
                   command=lambda: self._inline_mgr.select_all()).grid(
                       row=0, column=0, padx=(0, 5))
        ttk.Button(mf, text="Deselect All",
                   command=lambda: self._inline_mgr.deselect_all()).grid(
                       row=0, column=1, padx=5)
        ttk.Button(mf, text="Remove Selected",
                   command=self.remove_sample).grid(
                       row=0, column=2, padx=5)
        ttk.Button(mf, text="Clear All",
                   command=self.clear_all_samples).grid(
                       row=0, column=3, padx=5)
        # Removed Import from UG Sample Sheet and Paste Samples buttons

    def _build_status_bar(self):
        """Status bar below the buttons: sample counter + duplicate notice."""
        sf = ttk.Frame(self)
        sf.grid(row=4, column=0, sticky='ew', pady=(5, 0))
        sf.columnconfigure(1, weight=1)  # push error text to the right

        # Sample counter (left-aligned)
        self._sample_count_var = tk.StringVar(value="Samples: 0")
        ttk.Label(sf, textvariable=self._sample_count_var,
                  font=('TkDefaultFont', 12, 'bold')).grid(
                      row=0, column=0, sticky=tk.W)

        # Duplicate error notice (right-aligned, red)
        self._dup_error_var = tk.StringVar(value="")
        self._dup_error_label = tk.Label(
            sf, textvariable=self._dup_error_var,
            fg='#cc0000', font=('TkDefaultFont', 9, 'bold'),
            anchor=tk.E)
        self._dup_error_label.grid(row=0, column=1, sticky=tk.E)

    # ==================================================================
    # Public API
    # ==================================================================

    def rebuild(self):
        """Rebuild input fields + tree columns after optional-column change."""
        self._build_input_fields()

        current = list(self.samples)
        self.samples_tree.delete(*self.samples_tree.get_children())

        base = CORE_COLUMNS
        opt_names = tuple(c['name'] for c in self._get_optional_columns())
        all_cols = (COL_SELECT,) + base + opt_names

        self.samples_tree.configure(columns=all_cols)
        self.samples_tree.heading(COL_SELECT, text="\u2713")
        self.samples_tree.column(COL_SELECT, width=40, anchor=tk.CENTER,
                                 stretch=False)
        for c in all_cols[1:]:
            self.samples_tree.heading(c, text=c)
            self.samples_tree.column(c, width=150)

        for s in current:
            vals = [CHECK_OFF,
                    s.get(COL_SAMPLE_ID, ''),
                    s.get(COL_LIBRARY_NAME, ''),
                    s.get(COL_BARCODE_NUM, ''),
                    s.get(COL_BARCODE_SEQ, '')]
            for cn in opt_names:
                vals.append(s.get(cn, ''))
            self.samples_tree.insert('', tk.END, values=tuple(vals))

        self.check_duplicates()
        # Force tkinter to render all geometry changes immediately
        self.update_idletasks()

    def update_application_type(self, app_name, version=""):
        """Called when the global application selection or baseline version changes."""
        if COL_APP_TYPE in self.optional_widgets:
            # Try version-specific application_type first (SMDB mode)
            at = ""
            if version:
                at = self.data_manager.application_version_types.get((app_name, version), '')
            # Fall back to default application_type
            if not at:
                at = self.data_manager.application_types.get(app_name, '')
            self.optional_widgets[COL_APP_TYPE]['var'].set(at)

    def on_columns_removed(self, removed_name):
        """Purge data for a removed optional column from all samples."""
        for s in self.samples:
            s.pop(removed_name, None)

    # ==================================================================
    # Sample CRUD
    # ==================================================================

    def add_sample(self):
        """Validate inputs, build a sample dict, and add it to the tree."""
        # Sync barcode sequence from the lookup table before reading values,
        # in case <<ComboboxSelected>> didn't fire (e.g. autocomplete popup).
        self._on_barcode_change()

        # Read base field values from the input row
        sid = self.sample_id_entry.get().strip()
        lib = self.library_name_entry.get().strip()
        bc_num = self.barcode_var.get()
        bc_seq = self.barcode_sequence_entry.get().strip()

        # --- Validation ---
        if not sid:
            messagebox.showwarning("Validation Error", "Sample_ID is required.")
            return
        if not validate_sample_id(sid):
            messagebox.showwarning(
                "Validation Error",
                "Sample_ID can only contain letters, numbers, "
                "hyphens (-), underscores (_), and periods (.).")
            return
        if not lib:
            messagebox.showwarning("Validation Error",
                                   "Library_name is required.")
            return
        if not validate_library_name(lib):
            messagebox.showwarning(
                "Validation Error",
                "Library_name can only contain letters, numbers, "
                "hyphens (-), underscores (_), and periods (.).")
            return
        if not bc_num:
            messagebox.showwarning("Validation Error",
                                   "Index_Barcode_Num is required.")
            return
        if not bc_seq:
            messagebox.showwarning("Validation Error",
                                   "Index_Barcode_Sequence is required.")
            return

        # --- Cross-check barcode number against the known sequence ---
        # The sequence field can lag behind when the user types and selects
        # from the autocomplete popup without the <<ComboboxSelected>> event
        # firing reliably.  Re-derive the sequence here as the authoritative
        # source of truth.
        if bc_num in self.data_manager.barcodes:
            expected_seq = self.data_manager.barcodes[bc_num]
            if bc_seq != expected_seq:
                # Auto-correct the stale sequence silently and continue
                bc_seq = expected_seq
                self.barcode_sequence_entry.config(state='normal')
                self.barcode_sequence_entry.delete(0, tk.END)
                self.barcode_sequence_entry.insert(0, bc_seq)
                self.barcode_sequence_entry.config(state='readonly')

        # --- Gather optional column values from input widgets ---
        opt_vals = {}
        for col in self._get_optional_columns():
            winfo = self.optional_widgets.get(col['name'])
            if not winfo:
                continue
            if winfo['type'] == 'dropdown':
                opt_vals[col['name']] = winfo['var'].get()
            elif winfo['type'] == 'checkbox':
                opt_vals[col['name']] = 'TRUE' if winfo['var'].get() else ''
            else:
                opt_vals[col['name']] = winfo['widget'].get().strip()

        # Build a sample dict + tree row values via the service layer
        sample, tree_vals = build_sample_data(
            sid, lib, bc_num, bc_seq,
            optional_columns=self._get_optional_columns(),
            optional_values=opt_vals,
        )

        # Insert into Treeview and backing list
        item_id = self.samples_tree.insert('', tk.END, values=tuple(tree_vals))
        self.samples.append(sample)
        self._inline_mgr.push_add_undo([item_id])
        self.check_duplicates()  # highlight any new duplicates

        # Clear inputs for quick sequential entry (keep barcode + app_type)
        self.sample_id_entry.delete(0, tk.END)
        self.library_name_entry.delete(0, tk.END)
        for cn, wi in self.optional_widgets.items():
            if cn == COL_APP_TYPE:
                continue
            if wi['type'] == 'dropdown':
                wi['var'].set('')
            elif wi['type'] == 'checkbox':
                wi['var'].set(False)
            else:
                wi['widget'].delete(0, tk.END)

        self.sample_id_entry.focus()

    def remove_sample(self):
        """Remove all checked (☑) samples from the tree and backing list."""
        checked = self._inline_mgr.get_checked_items()
        if not checked:
            messagebox.showwarning("No Selection",
                                   "Please check the samples you want to remove.")
            return
        # Snapshot rows for undo (ascending index order)
        removed_rows = []
        for item in checked:
            idx = self.samples_tree.index(item)
            tree_vals = tuple(self.samples_tree.item(item)['values'])
            sample_copy = dict(self.samples[idx]) if idx < len(self.samples) else {}
            removed_rows.append((idx, tree_vals, sample_copy))
        # Delete in reverse order to preserve indices
        for item in reversed(checked):
            idx = self.samples_tree.index(item)
            self.samples_tree.delete(item)
            if idx < len(self.samples):
                self.samples.pop(idx)
        self._inline_mgr.push_remove_undo(removed_rows)
        self.check_duplicates()

    def clear_all_samples(self):
        if not self.samples:
            return
        if messagebox.askyesno("Confirm",
                               "Are you sure you want to clear all samples?"):
            self.samples_tree.delete(*self.samples_tree.get_children())
            self.samples.clear()
            self._update_status()

    def load_samples(self, samples):
        """
        Replace the current samples with the given list of sample dicts.

        Used by the Sample Sheet Viewer's "Copy to Generator" action. Clears
        the existing rows, autofills missing barcode sequences and (when the
        column is present) application types, then inserts each row.

        Args:
            samples: list of dicts keyed by the generator's column names
                (``Sample_ID``, ``Library_name``, ``Index_Barcode_Num``,
                ``Index_Barcode_Sequence`` and any optional columns).
        """
        self.samples_tree.delete(*self.samples_tree.get_children())
        self.samples.clear()

        app = self._get_current_application()
        opt_cols = self._get_optional_columns()
        opt_names = [c['name'] for c in opt_cols]

        for src in samples:
            s = dict(src)

            barcode_num = s.get(COL_BARCODE_NUM, '')
            if barcode_num:
                barcode_num = normalize_barcode_num(barcode_num)
                s[COL_BARCODE_NUM] = barcode_num
            barcode_seq = s.get(COL_BARCODE_SEQ, '')
            if barcode_num and not barcode_seq:
                barcode_seq = self.data_manager.barcodes.get(barcode_num, '')
                if not barcode_seq:
                    barcode_seq = self.data_manager.barcodes_internal.get(
                        barcode_num, '')
                s[COL_BARCODE_SEQ] = barcode_seq

            if COL_APP_TYPE in opt_names and not s.get(COL_APP_TYPE):
                if app in self.data_manager.application_types:
                    s[COL_APP_TYPE] = self.data_manager.application_types[app]

            tree_vals = [CHECK_OFF,
                         s.get(COL_SAMPLE_ID, ''), s.get(COL_LIBRARY_NAME, ''),
                         s.get(COL_BARCODE_NUM, ''), s.get(COL_BARCODE_SEQ, '')]
            for col in opt_cols:
                tree_vals.append(s.get(col['name'], ''))
            self.samples_tree.insert('', tk.END, values=tuple(tree_vals))
            self.samples.append(s)

        self.check_duplicates()
        self._update_status()


    # ==================================================================
    # Internal Barcode Detection and Conversion
    # ==================================================================

    def _has_internal_barcodes(self, samples):
        """
        Check if any samples contain internal barcodes (UG-### format).
        
        Args:
            samples: List of sample dictionaries
            
        Returns:
            bool: True if any sample has a UG-### barcode
        """
        for sample in samples:
            barcode_num = sample.get(COL_BARCODE_NUM, '')
            if barcode_num.startswith('UG-'):
                return True
        return False
    
    def _convert_internal_to_z_barcodes(self, samples):
        """
        Convert internal barcodes (UG-###) to Z#### format using ug_to_z mapping.
        Updates both barcode number and sequence in place.
        
        Args:
            samples: List of sample dictionaries to modify in place
            
        Returns:
            tuple: (converted_count, unconvertible_count)
        """
        converted = 0
        unconvertible = 0
        
        for sample in samples:
            barcode_num = sample.get(COL_BARCODE_NUM, '')
            if barcode_num.startswith('UG-'):
                # Try to convert using ug_to_z mapping
                z_barcode = self.data_manager.ug_to_z.get(barcode_num)
                if z_barcode:
                    # Update barcode number
                    sample[COL_BARCODE_NUM] = z_barcode
                    # Update sequence from Z barcodes dictionary
                    sample[COL_BARCODE_SEQ] = self.data_manager.barcodes.get(z_barcode, '')
                    converted += 1
                else:
                    # Barcode cannot be converted (no mapping exists)
                    unconvertible += 1
        
        return converted, unconvertible

    # ==================================================================
    # Paste / Import
    # ==================================================================

    def paste_samples(self, event=None):
        """Paste tab/comma-separated sample rows from the clipboard."""
        try:
            # Access clipboard directly via tk instance
            text = self.tk.call('clipboard', 'get')
        except tk.TclError:
            messagebox.showwarning("Paste Error",
                                   "No valid text data found in clipboard.")
            return
        if not text:
            return

        try:
            app = self._get_current_application()
            added, skipped = parse_clipboard(
                text,
                barcodes=self.data_manager.barcodes,
                barcodes_internal=self.data_manager.barcodes_internal,
                optional_columns=self._get_optional_columns(),
                application_types=self.data_manager.application_types,
                current_app=app,
            )
            
            # Check for internal barcodes when internal mode is OFF
            if added and not self.data_manager.internal_mode and self._has_internal_barcodes(added):
                if self.data_manager.internal_barcodes_available:
                    response = messagebox.askyesno(
                        "Internal Barcodes Detected",
                        "Internal barcodes (UG-###) were detected in the pasted data.\n\n"
                        "Would you like to use internal barcode mode?\n\n"
                        "• Yes: Enable internal barcode mode and keep UG-### IDs\n"
                        "• No: Convert to Z#### barcode IDs",
                        icon='question'
                    )
                    
                    if response:  # User chose Yes - enable internal mode
                        if self._on_enable_internal_mode:
                            self._on_enable_internal_mode()
                    else:  # User chose No - convert to Z barcodes
                        converted, unconvertible = self._convert_internal_to_z_barcodes(added)
                        if unconvertible > 0:
                            messagebox.showwarning(
                                "Conversion Warning",
                                f"{unconvertible} internal barcode(s) could not be converted "
                                f"(no Z#### mapping exists).\n\n"
                                f"Successfully converted: {converted}"
                            )
                else:
                    # Internal barcodes not available - must convert
                    messagebox.showinfo(
                        "Internal Barcodes Detected",
                        "Internal barcodes (UG-###) were detected, but internal barcode data is not available.\n\n"
                        "Converting to Z#### barcode IDs..."
                    )
                    converted, unconvertible = self._convert_internal_to_z_barcodes(added)
                    if unconvertible > 0:
                        messagebox.showwarning(
                            "Conversion Warning",
                            f"{unconvertible} internal barcode(s) could not be converted."
                        )
            
            added_items = []
            for s in added:
                tree_vals = [CHECK_OFF,
                             s[COL_SAMPLE_ID], s[COL_LIBRARY_NAME],
                             s[COL_BARCODE_NUM],
                             s[COL_BARCODE_SEQ]]
                for col in self._get_optional_columns():
                    tree_vals.append(s.get(col['name'], ''))
                item_id = self.samples_tree.insert('', tk.END, values=tuple(tree_vals))
                self.samples.append(s)
                added_items.append(item_id)

            if added_items:
                self._inline_mgr.push_add_undo(added_items)

            self.check_duplicates()

            if added:
                msg = f"Successfully pasted {len(added)} sample(s)."
                if skipped:
                    msg += f"\n{skipped} row(s) skipped (empty or invalid format)."
                # Check for validation issues after paste
                invalid_info = find_invalid_characters(self.samples)
                if invalid_info['invalid_sample_ids'] or invalid_info['invalid_library_names']:
                    invalid_count = len(invalid_info['invalid_sample_ids']) + len(invalid_info['invalid_library_names'])
                    msg += f"\n\nWarning: {invalid_count} entries contain special characters."
                    msg += "\nThey are highlighted in orange. Check the status bar for details."
                messagebox.showinfo("Paste Complete", msg)
            elif skipped:
                messagebox.showwarning(
                    "Paste Failed",
                    f"All {skipped} row(s) were skipped (empty or invalid format).")
        except Exception as e:
            messagebox.showerror("Paste Error",
                                 f"Error pasting data: {str(e)}")

    def import_samples_csv(self):
        """Import samples (and optionally [Global] data) from a CSV file."""
        filename = filedialog.askopenfilename(
            title="Select CSV file to import",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")])
        if not filename:
            return


        try:
            # Parse the CSV into global data, sample dicts, and extra columns
            result = parse_import_csv(filename)
            if len(result) == 5:
                global_data, csv_samples, extra_cols, non_ascii_removed, affected_count = result
            elif len(result) == 4:
                global_data, csv_samples, extra_cols, non_ascii_removed = result
                affected_count = 0
            else:
                global_data, csv_samples, extra_cols = result
                non_ascii_removed = False
                affected_count = 0
            if non_ascii_removed:
                msg = f"Some non-ASCII characters were found and removed from the imported file.\n\n{affected_count} field(s) had non-ASCII characters removed.\n\nPlease review your data for accuracy."
                messagebox.showwarning(
                    "Non-ASCII Characters Removed",
                    msg)

            # If [Global] section was found, send it to the global panel
            if global_data and self._on_global_import:
                self._on_global_import(global_data)

            # If CSV has columns we don't have yet, tell the column manager
            existing = {c['name'] for c in self._get_optional_columns()}
            new_cols = [c for c in extra_cols if c not in existing]
            if new_cols and self._on_columns_detected:
                self._on_columns_detected(new_cols)

            # Auto-fill barcode sequences for any missing sequences
            for s in csv_samples:
                barcode_num = s.get(COL_BARCODE_NUM, '')
                barcode_seq = s.get(COL_BARCODE_SEQ, '')
                
                # Normalize barcode number (convert bare numbers like "121" to "UG-121")
                if barcode_num:
                    barcode_num = normalize_barcode_num(barcode_num)
                    s[COL_BARCODE_NUM] = barcode_num
                
                if barcode_num and not barcode_seq:
                    # Check standard barcodes first, then internal
                    barcode_seq = self.data_manager.barcodes.get(barcode_num, '')
                    if not barcode_seq:
                        barcode_seq = self.data_manager.barcodes_internal.get(barcode_num, '')
                    s[COL_BARCODE_SEQ] = barcode_seq

            # Check for internal barcodes when internal mode is OFF
            if csv_samples and not self.data_manager.internal_mode and self._has_internal_barcodes(csv_samples):
                if self.data_manager.internal_barcodes_available:
                    response = messagebox.askyesno(
                        "Internal Barcodes Detected",
                        "Internal barcodes (UG-###) were detected in the imported file.\n\n"
                        "Would you like to use internal barcode mode?\n\n"
                        "• Yes: Enable internal barcode mode and keep UG-### IDs\n"
                        "• No: Convert to Z#### barcode IDs",
                        icon='question'
                    )
                    
                    if response:  # User chose Yes - enable internal mode
                        if self._on_enable_internal_mode:
                            self._on_enable_internal_mode()
                    else:  # User chose No - convert to Z barcodes
                        converted, unconvertible = self._convert_internal_to_z_barcodes(csv_samples)
                        if unconvertible > 0:
                            messagebox.showwarning(
                                "Conversion Warning",
                                f"{unconvertible} internal barcode(s) could not be converted "
                                f"(no Z#### mapping exists).\n\n"
                                f"Successfully converted: {converted}"
                            )
                else:
                    # Internal barcodes not available - must convert
                    messagebox.showinfo(
                        "Internal Barcodes Detected",
                        "Internal barcodes (UG-###) were detected, but internal barcode data is not available.\n\n"
                        "Converting to Z#### barcode IDs..."
                    )
                    converted, unconvertible = self._convert_internal_to_z_barcodes(csv_samples)
                    if unconvertible > 0:
                        messagebox.showwarning(
                            "Conversion Warning",
                            f"{unconvertible} internal barcode(s) could not be converted."
                        )

            # Insert each sample row into the tree
            app = self._get_current_application()
            imported_items = []
            for s in csv_samples:
                # Auto-fill application_type if missing
                if (COL_APP_TYPE in [c['name'] for c in self._get_optional_columns()]
                        and not s.get(COL_APP_TYPE)):
                    if app in self.data_manager.application_types:
                        s[COL_APP_TYPE] = (
                            self.data_manager.application_types[app])

                tree_vals = [CHECK_OFF,
                             s[COL_SAMPLE_ID], s[COL_LIBRARY_NAME],
                             s[COL_BARCODE_NUM],
                             s[COL_BARCODE_SEQ]]
                for col in self._get_optional_columns():
                    tree_vals.append(s.get(col['name'], ''))
                item_id = self.samples_tree.insert('', tk.END, values=tuple(tree_vals))
                self.samples.append(s)
                imported_items.append(item_id)

            if imported_items:
                self._inline_mgr.push_add_undo(imported_items)

            self.check_duplicates()
            messagebox.showinfo(
                "Import Complete",
                f"Successfully imported {len(csv_samples)} samples "
                "from [Samples] section.")

        except Exception as e:
            import traceback
            traceback.print_exc()
            messagebox.showerror("Import Error",
                                 f"Error importing CSV: {str(e)}")

    # ==================================================================
    # Duplicate detection
    # ==================================================================

    def check_duplicates(self):
        """Scan all samples for duplicate IDs/barcodes and invalid characters,
        highlight rows, and update the status-bar error text."""
        dup_info = find_duplicates(self.samples)
        invalid_info = find_invalid_characters(self.samples)

        # Clear all existing tags first
        for item in self.samples_tree.get_children():
            self.samples_tree.item(item, tags=())

        # Apply tags to rows with issues
        for item in self.samples_tree.get_children():
            vals = self.samples_tree.item(item)['values']
            sid = vals[1]
            lib = vals[2]
            bc = vals[3]
            tags = []
            
            # Check for duplicates (higher priority - red)
            if (sid in dup_info['sample_id_duplicates']
                    or bc in dup_info['barcode_duplicates']):
                tags.append('duplicate')
            # Check for invalid characters (orange)
            elif (sid in invalid_info['invalid_sample_ids']
                    or lib in invalid_info['invalid_library_names']):
                tags.append('invalid')
            
            if tags:
                self.samples_tree.item(item, tags=tuple(tags))

        # Update the status bar with both duplicate and validation errors
        self._update_status(dup_info, invalid_info)

        return dup_info, invalid_info

    def _update_status(self, dup_info=None, invalid_info=None):
        """Refresh the sample counter and error text (duplicates + invalid characters)."""
        # Sample counter
        count = len(self.samples)
        self._sample_count_var.set(f"Samples: {count}")

        # Gather validation errors
        if dup_info is None:
            dup_info = find_duplicates(self.samples)
        if invalid_info is None:
            invalid_info = find_invalid_characters(self.samples)
            
        parts = []
        
        # Duplicate errors
        if dup_info['sample_id_duplicates']:
            ids = ', '.join(str(s) for s in dup_info['sample_id_duplicates'])
            parts.append(f"Duplicate Sample IDs: {ids}")
        if dup_info['barcode_duplicates']:
            bcs = ', '.join(str(b) for b in dup_info['barcode_duplicates'])
            parts.append(f"Duplicate Barcodes: {bcs}")
            
        # Invalid character errors
        if invalid_info['invalid_sample_ids']:
            count_invalid_ids = len(invalid_info['invalid_sample_ids'])
            parts.append(f"Invalid Sample IDs ({count_invalid_ids} with special characters)")
        if invalid_info['invalid_library_names']:
            count_invalid_libs = len(invalid_info['invalid_library_names'])
            parts.append(f"Invalid Library Names ({count_invalid_libs} with special characters)")
            
        self._dup_error_var.set('  |  '.join(parts) if parts else '')

    # ==================================================================
    # Internal event handlers
    # ==================================================================

    def _on_undo(self, event=None):
        """Handle Ctrl+Z: undo the most recent action."""
        self._inline_mgr.undo()

    def _on_redo(self, event=None):
        """Handle Ctrl+Y: redo the most recently undone action."""
        self._inline_mgr.redo()

    def _on_barcode_change(self, event=None):
        """Auto-fill barcode sequence when a barcode number is selected."""
        bc = self.barcode_var.get()
        seq = None
        
        # Check both standard and internal barcode dictionaries
        if bc in self.data_manager.barcodes:
            seq = self.data_manager.barcodes[bc]
        elif bc in self.data_manager.barcodes_internal:
            seq = self.data_manager.barcodes_internal[bc]
        
        if seq is not None:
            # Temporarily enable the entry to write the sequence, then lock it
            self.barcode_sequence_entry.config(state='normal')
            self.barcode_sequence_entry.delete(0, tk.END)
            self.barcode_sequence_entry.insert(0, seq)
            self.barcode_sequence_entry.config(state='readonly')
