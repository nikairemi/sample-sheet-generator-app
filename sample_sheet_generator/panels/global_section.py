"""
Global Section Panel
====================
The [Global] metadata section of the UI — application selection,
destination, baseline version, CR0ID, output signature, and SMDB controls.
"""

import tkinter as tk
from tkinter import ttk, messagebox

from ..widgets.autocomplete_combobox import AutocompleteCombobox
from ..widgets.toggle_field import ToggleField
from ..widgets.dialogs import SMDBDownloadDialog
from ..smdb_downloader import download_applications
from ..constants import (
    DEFAULT_APPLICATION,
    CUSTOM_APPLICATION,
    CUSTOM_DESTINATION,
    GLOBAL_MAX,
)


class GlobalSection(ttk.LabelFrame):
    """
    Encapsulates the entire [Global] metadata section.

    Communicates outward exclusively via callbacks:

    * ``on_application_change(app_name)`` — fired when the application
      selection changes (so the samples panel can update application_type).
    """

    def __init__(self, master, data_manager, *,
                 on_application_change=None, **kwargs):
        super().__init__(master, text="[Global] Section - Metadata",
                         padding="10", **kwargs)
        self.data_manager = data_manager
        self._on_application_change_cb = on_application_change

        # SMDB base URL (persisted via settings)
        self.smdb_base_url = ''

        # UMA email (persisted via settings; password is never persisted)
        self.smdb_email = ''

        self.columnconfigure(1, minsize=250)
        self.columnconfigure(2, weight=1)

        self._build_application_row()
        self._build_destination_row()
        self._build_baseline_row()
        self._build_cr0id_row()
        self._build_md5_row()
        self._build_max_row()
        self._build_boost_row()
        self._build_smdb_row()

    # ==================================================================
    # Widget construction
    # ==================================================================

    def _build_application_row(self):
        """Row 0 — application dropdown + custom entry."""
        ttk.Label(self, text="application:").grid(
            row=0, column=0, sticky=tk.W, pady=5)

        app_frame = ttk.Frame(self)
        app_frame.grid(row=0, column=1, sticky='we', pady=5, padx=(5, 0))
        app_frame.columnconfigure(1, weight=1)

        default_app = (DEFAULT_APPLICATION
                   if DEFAULT_APPLICATION in self.data_manager.applications
                   else "")
        self.application_var = tk.StringVar(value=default_app)
        self.application_dropdown = AutocompleteCombobox(
            app_frame, values=self.data_manager.applications, width=30,
        )
        self.application_dropdown.set(default_app)
        self.application_dropdown.grid(row=0, column=0, sticky=tk.W)
        self.application_dropdown.bind(
            '<<ComboboxSelected>>', self._on_application_change)

        # Keep the StringVar in sync with the widget
        self.application_dropdown.configure(textvariable=self.application_var)

        # Custom entry (hidden by default)
        self.application_custom = ttk.Entry(app_frame, width=40)
        self.application_custom.grid(row=0, column=1, sticky='we', padx=(5, 0))
        self.application_custom.grid_remove()

        # Description (Text widget for mixed bold/normal formatting)
        self._app_desc = tk.Text(
            self, height=1, borderwidth=0, highlightthickness=0,
            background=self.winfo_toplevel().cget('background'),
            foreground='gray', wrap='none', cursor='arrow',
            font=('TkDefaultFont', 12, 'italic'))
        self._app_desc.tag_configure('bold', font=('TkDefaultFont', 12, 'bold italic'))
        self._app_desc.config(state='disabled')
        self._app_desc.grid(row=0, column=2, sticky=tk.W, padx=(10, 0), pady=5)
        self._update_application_description()

    def _build_destination_row(self):
        """Row 1 — destinationTag with toggle."""
        dest_label_frame = ttk.Frame(self)
        dest_label_frame.grid(row=1, column=0, sticky=tk.W, pady=5)

        self.destination_enabled_var = tk.BooleanVar(value=True)
        self._dest_checkbox = ttk.Checkbutton(
            dest_label_frame, text="destinationTag:",
            variable=self.destination_enabled_var,
            command=self._on_destination_toggle,
        )
        self._dest_checkbox.grid(row=0, column=0, sticky=tk.W)

        self.dest_frame = ttk.Frame(self)
        self.dest_frame.grid(row=1, column=1, sticky=tk.W, pady=5, padx=(5, 0))
        self.dest_frame.columnconfigure(1, weight=1)

        self.destination_var = tk.StringVar(value="ultima")
        self.destination_dropdown = AutocompleteCombobox(
            self.dest_frame, values=self.data_manager.destinations, width=20,
        )
        self.destination_dropdown.set("ultima")
        self.destination_dropdown.configure(textvariable=self.destination_var)
        self.destination_dropdown.grid(row=0, column=0, sticky=tk.W)
        self.destination_dropdown.bind(
            '<<ComboboxSelected>>', self._on_destination_change)

        self.destination_custom = ttk.Entry(self.dest_frame, width=30)
        self.destination_custom.grid(row=0, column=1, sticky='we', padx=(5, 0))
        self.destination_custom.grid_remove()

        self._dest_desc = ttk.Label(
            self, text="", foreground="gray",
            font=('TkDefaultFont', 12, 'italic'))
        self._dest_desc.grid(row=1, column=2, sticky=tk.W, padx=(10, 0), pady=5)
        self._update_destination_description()

    def _build_baseline_row(self):
        """Row 2 — baseline_version."""
        bl_frame = ttk.Frame(self)
        bl_frame.grid(row=2, column=0, sticky=tk.W, pady=5)

        self.baseline_enabled_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            bl_frame, text="baseline_version:",
            variable=self.baseline_enabled_var,
            command=self._on_baseline_toggle,
        ).grid(row=0, column=0, sticky=tk.W)

        self.baseline_version_var = tk.StringVar(value="")
        self.baseline_version = ttk.Combobox(
            self, textvariable=self.baseline_version_var, width=28)
        self.baseline_version.grid(row=2, column=1, sticky=tk.W, pady=5, padx=(5, 0))
        self.baseline_version.grid_remove()
        self.baseline_version.bind('<<ComboboxSelected>>', self._on_baseline_version_change)

        ttk.Label(
            self,
            text="Specific Baseline Version (i.e. 1.9.0.0, 0.0.0.0.1). "
                 "Leaving blank will default to newest version.",
            foreground="gray", font=('TkDefaultFont', 12, 'italic'),
        ).grid(row=2, column=2, sticky=tk.W, padx=(10, 0), pady=5)

    def _build_cr0id_row(self):
        """Row 3 — CR0ID."""
        cr0id_frame = ttk.Frame(self)
        cr0id_frame.grid(row=3, column=0, sticky=tk.W, pady=5)

        self.cr0id_enabled_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            cr0id_frame, text="CR0ID:",
            variable=self.cr0id_enabled_var,
            command=self._on_cr0id_toggle,
        ).grid(row=0, column=0, sticky=tk.W)

        self.cr0id = ttk.Entry(self, width=30)
        self.cr0id.grid(row=3, column=1, sticky=tk.W, pady=5, padx=(5, 0))
        self.cr0id.grid_remove()

        ttk.Label(
            self,
            text="Customer Project Code (i.e. CR0-679, CR0-433-001)",
            foreground="gray", font=('TkDefaultFont', 12, 'italic'),
        ).grid(row=3, column=2, sticky=tk.W, padx=(10, 0), pady=5)

    def _build_md5_row(self):
        """Row 4 — Enable Output Signature."""
        self.md5_enabled_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            self, text="Enable Output Signature",
            variable=self.md5_enabled_var,
        ).grid(row=4, column=0, sticky=tk.W, pady=5)

        ttk.Label(
            self, text="Generate MD5 checksum",
            foreground="gray", font=('TkDefaultFont', 12, 'italic'),
        ).grid(row=4, column=2, sticky=tk.W, padx=(10, 0), pady=5)

    def _build_max_row(self):
        """Row 5 — Max global flag."""
        self.max_enabled_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            self, text="Enable UGSB5 mode",
            variable=self.max_enabled_var,
        ).grid(row=5, column=0, sticky=tk.W, pady=5)

        ttk.Label(
            self, text="Write Max=TRUE in [Global]",
            foreground="gray", font=('TkDefaultFont', 12, 'italic'),
        ).grid(row=5, column=2, sticky=tk.W, padx=(10, 0), pady=5)

    def _build_boost_row(self):
        """Row 6 — Boost flag (selects the Boost application mapping on register)."""
        self.boost_enabled_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            self, text="Boost",
            variable=self.boost_enabled_var,
        ).grid(row=6, column=0, sticky=tk.W, pady=5)

        ttk.Label(
            self, text="Register with the Boost application variant (default: False)",
            foreground="gray", font=('TkDefaultFont', 12, 'italic'),
        ).grid(row=6, column=2, sticky=tk.W, padx=(10, 0), pady=5)

    def _build_smdb_row(self):
        """Rows 7-8 — SMDB toggle + download button."""
        self.smdb_enabled_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            self, text="Use SMDB Applications",
            variable=self.smdb_enabled_var,
            command=self._on_smdb_toggle,
        ).grid(row=7, column=0, sticky=tk.W, pady=5)

        ttk.Label(
            self,
            text="Switch to applications downloaded from SMDB (requires download first)",
            foreground="gray", font=('TkDefaultFont', 12, 'italic'),
        ).grid(row=7, column=2, sticky=tk.W, padx=(10, 0), pady=5)

        ttk.Button(
            self, text="Download Applications from SMDB",
            command=self._on_smdb_download,
        ).grid(row=8, column=0, columnspan=2, sticky=tk.W, pady=5)

        self.smdb_status_label = ttk.Label(
            self, text="", foreground="gray",
            font=('TkDefaultFont', 12, 'italic'),
        )
        self.smdb_status_label.grid(row=7, column=2, sticky=tk.W, padx=(10, 0), pady=5)

    # ==================================================================
    # Public API — used by app.py compositor and settings
    # ==================================================================

    def get_global_data(self):
        """
        Return the [Global] section as a dict suitable for export.

        Only includes fields that are enabled and non-empty.
        """
        data = {}
        if self.destination_enabled_var.get():
            if self.destination_var.get() == CUSTOM_DESTINATION:
                data['destinationTag'] = self.destination_custom.get().strip()
            else:
                data['destinationTag'] = self.destination_var.get()

        if self.application_var.get() == CUSTOM_APPLICATION:
            data['application'] = self.application_custom.get().strip()
        else:
            data['application'] = self.application_var.get()

        baseline = self.baseline_version_var.get().strip()
        if self.baseline_enabled_var.get() and baseline:
            data['baseline_version'] = baseline

        cr0id = self.cr0id.get().strip()
        if self.cr0id_enabled_var.get() and cr0id:
            data['CR0ID'] = cr0id

        if self.md5_enabled_var.get():
            data['output_signature'] = 'enable'

        if self.max_enabled_var.get():
            data[GLOBAL_MAX] = 'TRUE'

        return data

    def set_global_data(self, gd):
        """
        Populate the [Global] fields from an imported data dict.

        Args:
            gd: Dict with keys like ``application``, ``destinationTag``, etc.
        """
        if 'application' in gd:
            app_val = gd['application']
            if app_val in self.data_manager.applications:
                self.application_var.set(app_val)
            else:
                self.application_var.set(CUSTOM_APPLICATION)
                self.application_custom.delete(0, tk.END)
                self.application_custom.insert(0, app_val)
            self._on_application_change()

        if 'destinationTag' in gd:
            self.destination_enabled_var.set(True)
            self._on_destination_toggle()
            dest_val = gd['destinationTag']
            if dest_val in self.data_manager.destinations:
                self.destination_var.set(dest_val)
            else:
                self.destination_var.set(CUSTOM_DESTINATION)
                self.destination_custom.delete(0, tk.END)
                self.destination_custom.insert(0, dest_val)
            self._on_destination_change()

        if 'baseline_version' in gd:
            self.baseline_enabled_var.set(True)
            self._on_baseline_toggle()
            self.baseline_version_var.set(gd['baseline_version'])

        if 'CR0ID' in gd:
            self.cr0id_enabled_var.set(True)
            self._on_cr0id_toggle()
            self.cr0id.delete(0, tk.END)
            self.cr0id.insert(0, gd['CR0ID'])

        if 'output_signature' in gd:
            if gd['output_signature'].strip().lower() == 'enable':
                self.md5_enabled_var.set(True)

        if GLOBAL_MAX in gd:
            self.max_enabled_var.set(gd[GLOBAL_MAX].strip().upper() == 'TRUE')

    def get_current_application(self):
        """Return the effective application name (handles Custom)."""
        app = self.application_var.get()
        if app == CUSTOM_APPLICATION:
            app = self.application_custom.get().strip()
        return app
    
    def get_baseline_version(self):
        """Return the current baseline version."""
        if hasattr(self, 'baseline_version_var'):
            return self.baseline_version_var.get().strip()
        return ""

    def get_application_mapping_id(self):
        """
        Resolve the SampleDB application mapping ID for the current
        application + version selection.

        When the Boost toggle is enabled and a Boost variant exists for the
        selection, the Boost mapping ID is returned; otherwise the default
        (non-Boost) mapping ID is used. Only meaningful when SMDB applications
        are loaded.

        Returns:
            The mapping ID (str) if available, else None.
        """
        app = self.get_current_application()
        version = self.get_baseline_version()
        if self.boost_enabled_var.get():
            boost_ids = getattr(
                self.data_manager, 'application_version_boost_ids', {})
            boost_id = boost_ids.get((app, version))
            if boost_id:
                return boost_id
        version_ids = getattr(self.data_manager, 'application_version_ids', {})
        return version_ids.get((app, version))

    def get_state(self):
        """Serialise toggle/field states for settings persistence."""
        return {
            'destination_enabled': self.destination_enabled_var.get(),
            'baseline_enabled': self.baseline_enabled_var.get(),
            'cr0id_enabled': self.cr0id_enabled_var.get(),
            'md5_enabled': self.md5_enabled_var.get(),
            'max_enabled': self.max_enabled_var.get(),
            'boost_enabled': self.boost_enabled_var.get(),
            'smdb_enabled': self.smdb_enabled_var.get(),
            'destination': self.destination_var.get(),
            'destination_custom': self.destination_custom.get().strip(),
            'application': self.application_var.get(),
            'application_custom': self.application_custom.get().strip(),
            'baseline_version': self.baseline_version_var.get().strip(),
            'smdb_base_url': self.smdb_base_url,
            'smdb_email': self.smdb_email,
            'cr0id': self.cr0id.get().strip(),
        }

    def set_state(self, s):
        """Restore toggle/field states from a settings dict."""
        # Restore checkbox toggle states first (controls widget visibility)
        if 'destination_enabled' in s:
            self.destination_enabled_var.set(s['destination_enabled'])
            self._on_destination_toggle()

        if 'baseline_enabled' in s:
            self.baseline_enabled_var.set(s['baseline_enabled'])
            self._on_baseline_toggle()

        if 'cr0id_enabled' in s:
            self.cr0id_enabled_var.set(s['cr0id_enabled'])
            self._on_cr0id_toggle()

        if 'md5_enabled' in s:
            self.md5_enabled_var.set(s['md5_enabled'])

        if 'max_enabled' in s:
            self.max_enabled_var.set(s['max_enabled'])

        if 'boost_enabled' in s:
            self.boost_enabled_var.set(s['boost_enabled'])

        # Restore SMDB toggle (must happen before application restore
        # so the correct application list is loaded)
        if s.get('smdb_enabled', False):
            self.smdb_enabled_var.set(True)
            self._on_smdb_toggle()

        # Restore dropdown selections and custom text values
        if 'destination' in s:
            self.destination_var.set(s['destination'])
            self._on_destination_change()

        if 'destination_custom' in s and s.get('destination') == 'Custom':
            self.destination_custom.delete(0, tk.END)
            self.destination_custom.insert(0, s['destination_custom'])

        if 'application' in s:
            self.application_var.set(s['application'])
            self._on_application_change()

        if ('application_custom' in s
                and s.get('application') == 'Custom (Enter manually)'):
            self.application_custom.delete(0, tk.END)
            self.application_custom.insert(0, s['application_custom'])

        if 'smdb_base_url' in s:
            self.smdb_base_url = s['smdb_base_url']

        if 'smdb_email' in s:
            self.smdb_email = s['smdb_email']

        if 'baseline_version' in s:
            self.baseline_version_var.set(s['baseline_version'])

        if 'cr0id' in s:
            self.cr0id.delete(0, tk.END)
            self.cr0id.insert(0, s['cr0id'])

    # ==================================================================
    # Event handlers (private)
    # ==================================================================

    def _on_baseline_toggle(self):
        """Show/hide the baseline version input when checkbox is toggled."""
        if self.baseline_enabled_var.get():
            self.baseline_version.grid()
        else:
            self.baseline_version.grid_remove()

    def _on_cr0id_toggle(self):
        """Show/hide the CR0ID entry when checkbox is toggled."""
        if self.cr0id_enabled_var.get():
            self.cr0id.grid()
        else:
            self.cr0id.grid_remove()

    def _on_destination_toggle(self):
        """Show/hide the destination dropdown frame when checkbox is toggled."""
        if self.destination_enabled_var.get():
            self.dest_frame.grid()
        else:
            self.dest_frame.grid_remove()

    def _on_destination_change(self, event=None):
        """Show custom entry if 'Custom' is selected, update description."""
        if self.destination_var.get() == "Custom":
            self.destination_custom.grid()
            self.destination_custom.focus()
        else:
            self.destination_custom.grid_remove()
        self._update_destination_description()

    def _update_destination_description(self):
        desc = self.data_manager.destination_descriptions.get(
            self.destination_var.get(), "")
        self._dest_desc.config(text=desc)

    def _on_application_change(self, event=None):
        """Show/hide custom entry, update description, and notify compositor."""
        if self.application_var.get() == "Custom (Enter manually)":
            self.application_custom.grid()
            self.application_custom.focus()
        else:
            self.application_custom.grid_remove()
        self._update_application_description()

        if self.smdb_enabled_var.get():
            self._update_baseline_version_mode()

        # Notify the compositor (app.py) so other panels can react
        if self._on_application_change_cb:
            self._on_application_change_cb(self.get_current_application())

    def _on_baseline_version_change(self, event=None):
        """Update application description and application_type when a different version is selected."""
        self._update_application_description()
        
        # Notify the compositor (app.py) so samples panel updates application_type
        # based on the new baseline version's application_type values
        if self._on_application_change_cb:
            self._on_application_change_cb(self.get_current_application())

    def _update_application_description(self):
        app_name = self.application_var.get()
        version = getattr(self, 'baseline_version_var', None)
        version = version.get().strip() if version else ""

        # Try version-specific description first (SMDB mode)
        desc = ""
        if version:
            desc = self.data_manager.application_version_descriptions.get(
                (app_name, version), "")
        if not desc:
            desc = self.data_manager.application_descriptions.get(app_name, "")

        # Look up the preamp workflow ('free' or 'flex'), version-specific first
        workflow = ""
        if version:
            workflow = self.data_manager.application_version_workflows.get(
                (app_name, version), "")
        if not workflow:
            workflow = self.data_manager.application_workflows.get(app_name, "")

        # Prepend the workflow as a labeled segment so it shows next to the dropdown
        if workflow:
            workflow_segment = f"Workflow: {workflow}"
            desc = f"{workflow_segment}. {desc}" if desc else workflow_segment

        # Render into the Text widget with bold labels
        self._app_desc.config(state='normal')
        self._app_desc.delete('1.0', 'end')
        if desc:
            bold_labels = ['Workflow:', 'Sequencing Recipe:', 'Analysis Recipe:', 'Barcode Schema:']
            parts = desc.split('. ')
            for i, part in enumerate(parts):
                if i > 0:
                    self._app_desc.insert('end', '. ')
                tagged = False
                for label in bold_labels:
                    if part.startswith(label):
                        self._app_desc.insert('end', label, 'bold')
                        self._app_desc.insert('end', part[len(label):])
                        tagged = True
                        break
                if not tagged:
                    self._app_desc.insert('end', part)
        self._app_desc.config(state='disabled')

    # ------------------------------------------------------------------
    # SMDB helpers
    # ------------------------------------------------------------------

    def _on_smdb_toggle(self):
        """Switch between baseline and SMDB application lists."""
        use_smdb = self.smdb_enabled_var.get()

        # Guard: can't enable SMDB if the file hasn't been downloaded yet
        if use_smdb and not self.data_manager.has_smdb_applications():
            messagebox.showwarning(
                "SMDB File Missing",
                "No SMDB applications.csv found.\n\n"
                "Please click 'Download Applications from SMDB' first.",
            )
            self.smdb_enabled_var.set(False)
            return

        # Reload the application list from the selected source
        self.data_manager.load_applications(use_smdb=use_smdb)
        self._refresh_application_dropdown()
        self._update_baseline_version_mode()

        mode = "SMDB" if use_smdb else "Baseline"
        self.smdb_status_label.config(text=f"Switched to {mode} applications.")

    def _on_smdb_download(self):
        """Open the SMDB credential dialog and download in a background thread."""
        def _download(email, password, url, progress_fn):
            output_path = self.data_manager.get_smdb_csv_path()
            return download_applications(
                email, password, output_path,
                progress_callback=progress_fn,
                base_url=url,
            )

        def _on_success():
            self.smdb_status_label.config(
                text="SMDB applications.csv downloaded successfully.")
            if self.smdb_enabled_var.get():
                self.data_manager.load_applications(use_smdb=True)
                self._refresh_application_dropdown()
                self._update_baseline_version_mode()

        dlg = SMDBDownloadDialog(
            self.winfo_toplevel(),
            initial_url=self.smdb_base_url,
            download_callback=_download,
            on_success=_on_success,
        )
        # After the dialog is closed, persist URL if available
        if dlg.result and 'url' in dlg.result:
            self.smdb_base_url = dlg.result['url']

    def _refresh_application_dropdown(self):
        """Refresh the application dropdown after the data source changed."""
        current = self.application_var.get()
        self.application_dropdown.set_completion_list(
            self.data_manager.applications)

        if current in self.data_manager.applications:
            self.application_var.set(current)
        elif self.data_manager.applications:
            default = ("WGS Native"
                       if "WGS Native" in self.data_manager.applications
                       else self.data_manager.applications[0])
            self.application_var.set(default)

        self._on_application_change()

    def _update_baseline_version_mode(self):
        """Switch baseline_version between free-text (baseline) and
        restricted dropdown (SMDB) mode."""
        if self.smdb_enabled_var.get():
            # SMDB mode: populate dropdown with versions for selected app
            app_name = self.get_current_application()
            versions = self.data_manager.application_versions.get(app_name, [])
            self.baseline_version['values'] = versions
            self.baseline_version['state'] = 'readonly'
            if self.baseline_version_var.get() not in versions:
                self.baseline_version_var.set(versions[0] if versions else '')
        else:
            self.baseline_version['values'] = []
            self.baseline_version['state'] = 'normal'
