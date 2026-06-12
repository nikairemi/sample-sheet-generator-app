"""
Sample Sheet Viewer Panel
=========================
A read-only viewer for sample sheets (library pools) already registered in
SampleDB. Connects to the SampleDB REST API, lists registered library pools
with pagination/search, and shows the samples of a selected pool.

All network calls run in background daemon threads; UI updates are marshalled
back to the Tk main thread via ``self.after``.

Author: Nika Iremadze
"""

import re
import threading
import tkinter as tk
from tkinter import ttk

from ..constants import (
    COL_SAMPLE_ID, COL_LIBRARY_NAME, COL_BARCODE_NUM, COL_BARCODE_SEQ,
    COL_APP_TYPE, GLOBAL_APPLICATION, GLOBAL_BASELINE, GLOBAL_DESTINATION,
    GLOBAL_CR0ID, GLOBAL_MAX,
)
from ..services import library_pool_service


class SampleSheetViewerSection(ttk.Frame):
    """
    The Sample Sheet Viewer tab.

    Reuses the SMDB base URL and UMA email from the generator's settings (via
    the supplied accessor callables) so the user only needs to enter a
    password to connect. The password is cached in app memory via
    ``set_password`` for the session (never written to disk).

    Args:
        master: Parent widget (the Viewer notebook tab frame).
        data_manager: The app's DataManager, used to resolve the sequencing
            recipe, analysis recipe, and preamp workflow (Free/Flex) for a
            pool's application + version from the loaded SMDB application data.
        get_smdb_url: callable() -> str, returns the saved SMDB base URL.
        get_smdb_email: callable() -> str, returns the saved UMA email.
        get_password: callable() -> str, returns the cached session password.
        set_password: callable(str), caches the password for the session.
        set_smdb_url: callable(str), persists an edited SMDB base URL.
        set_smdb_email: callable(str), persists an edited UMA email.
        on_copy_to_generator: callable(global_data: dict, samples: list[dict]),
            invoked to load a pool's data into the Sample Sheet Generator tab.
    """

    PAGE_SIZE = 50

    def __init__(self, master, *, data_manager=None, get_smdb_url=None,
                 get_smdb_email=None, get_password=None, set_password=None,
                 set_smdb_url=None, set_smdb_email=None,
                 on_copy_to_generator=None, **kwargs):
        super().__init__(master, padding="10", **kwargs)

        self._data_manager = data_manager
        self._get_smdb_url = get_smdb_url or (lambda: '')
        self._get_smdb_email = get_smdb_email or (lambda: '')
        self._get_password = get_password or (lambda: '')
        self._set_password = set_password or (lambda _pw: None)
        self._set_smdb_url = set_smdb_url or (lambda _u: None)
        self._set_smdb_email = set_smdb_email or (lambda _e: None)
        self._on_copy_to_generator = on_copy_to_generator

        # Connection state
        self._token = None
        self._base_url = ''
        self._page_number = 1
        self._total = 0
        self._loading = False
        self._pool_names = {}  # tree item id -> library pool name
        self._current_pool = None  # full detail of the selected pool (for edits)
        self._is_new_sheet = False  # True when viewing an unregistered ("New") sheet

        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)

        self._build_connection_bar()
        self._build_toolbar()
        self._build_main_area()
        self._build_status_bar()

        self._set_controls_enabled(False)
        self._reset_attributes()

    # ==================================================================
    # Public API
    # ==================================================================

    def prefill_credentials(self):
        """
        Refresh the URL/email/password fields from the shared accessors.

        Called when the viewer tab is shown so values restored from settings
        (which load after this panel is constructed) appear in the form. Fields
        the user has already edited or that are already populated are left as-is.
        """
        if not self._url_entry.get().strip():
            self._url_entry.delete(0, tk.END)
            self._url_entry.insert(0, self._get_smdb_url())
        if not self._email_entry.get().strip():
            self._email_entry.delete(0, tk.END)
            self._email_entry.insert(0, self._get_smdb_email())
        if not self._pass_entry.get().strip():
            self._pass_entry.delete(0, tk.END)
            self._pass_entry.insert(0, self._get_password())

    # ==================================================================
    # Widget construction
    # ==================================================================

    def _build_connection_bar(self):
        """Connection row: URL, email, password, and Connect button."""
        conn = ttk.LabelFrame(self, text="SampleDB Connection", padding="10")
        conn.grid(row=0, column=0, sticky='ew', pady=(0, 10))
        conn.columnconfigure(1, weight=1)
        conn.columnconfigure(3, weight=1)

        ttk.Label(conn, text="SMDB URL:").grid(row=0, column=0, sticky=tk.W, padx=(0, 6), pady=3)
        self._url_entry = ttk.Entry(conn)
        self._url_entry.insert(0, self._get_smdb_url())
        self._url_entry.grid(row=0, column=1, sticky='ew', padx=(0, 12), pady=3)

        ttk.Label(conn, text="UMA Email:").grid(row=0, column=2, sticky=tk.W, padx=(0, 6), pady=3)
        self._email_entry = ttk.Entry(conn)
        self._email_entry.insert(0, self._get_smdb_email())
        self._email_entry.grid(row=0, column=3, sticky='ew', pady=3)

        ttk.Label(conn, text="Password:").grid(row=1, column=0, sticky=tk.W, padx=(0, 6), pady=3)
        self._pass_entry = ttk.Entry(conn, show="*")
        self._pass_entry.insert(0, self._get_password())
        self._pass_entry.grid(row=1, column=1, sticky='ew', padx=(0, 12), pady=3)
        self._pass_entry.bind('<Return>', lambda _e: self._on_connect())

        self._connect_btn = ttk.Button(conn, text="Connect", command=self._on_connect)
        self._connect_btn.grid(row=1, column=3, sticky=tk.E, pady=3)

    def _build_toolbar(self):
        """Search and filter controls."""
        container = ttk.Frame(self)
        container.grid(row=1, column=0, sticky='ew', pady=(0, 8))
        container.columnconfigure(0, weight=1)

        bar = ttk.Frame(container)
        bar.grid(row=0, column=0, sticky='ew')

        ttk.Label(bar, text="Search pool name:").pack(side=tk.LEFT)
        self._search_entry = ttk.Entry(bar, width=28)
        self._search_entry.pack(side=tk.LEFT, padx=(6, 6))
        self._search_entry.bind('<Return>', lambda _e: self._on_search())

        ttk.Label(bar, text="Sequenced:").pack(side=tk.LEFT, padx=(8, 2))
        self._seqed_var = tk.StringVar(value="Any")
        ttk.Combobox(bar, textvariable=self._seqed_var, values=["Any", "Yes", "No"],
                     state="readonly", width=5).pack(side=tk.LEFT)

        ttk.Label(bar, text="Analyzed:").pack(side=tk.LEFT, padx=(8, 2))
        self._analyzed_var = tk.StringVar(value="Any")
        ttk.Combobox(bar, textvariable=self._analyzed_var, values=["Any", "Yes", "No"],
                     state="readonly", width=5).pack(side=tk.LEFT)

        self._search_btn = ttk.Button(bar, text="Search", command=self._on_search)
        self._search_btn.pack(side=tk.LEFT, padx=(8, 0))
        self._refresh_btn = ttk.Button(bar, text="Refresh", command=self._on_refresh)
        self._refresh_btn.pack(side=tk.LEFT, padx=(6, 0))

        # Second row: look up an uploaded ("New") sample sheet by its library
        # pool ID (filename). SampleDB has no endpoint to list New sheets, so
        # they can only be fetched individually via
        # /api/v2/sample-sheets/{name}/parse, then registered by adding a
        # barcode in the Pool Details panel.
        lookup = ttk.Frame(container)
        lookup.grid(row=1, column=0, sticky='ew', pady=(6, 0))

        ttk.Label(lookup, text="Register New Sheet \u2014 Library Pool ID:").pack(side=tk.LEFT)
        self._lookup_entry = ttk.Entry(lookup, width=28)
        self._lookup_entry.pack(side=tk.LEFT, padx=(6, 6))
        self._lookup_entry.bind('<Return>', lambda _e: self._on_lookup_new())
        self._lookup_btn = ttk.Button(lookup, text="Look Up",
                                      command=self._on_lookup_new)
        self._lookup_btn.pack(side=tk.LEFT, padx=(2, 0))
        ttk.Label(
            lookup,
            text="(uploaded but not yet registered; add a barcode below to register)",
            foreground="gray", font=('TkDefaultFont', 8, 'italic')
        ).pack(side=tk.LEFT, padx=(8, 0))


    def _build_main_area(self):
        """Left: pool list. Right: selected pool's samples."""
        paned = ttk.PanedWindow(self, orient=tk.HORIZONTAL)
        paned.grid(row=2, column=0, sticky='nsew')

        # --- Left: library pool list (top) + pool details (bottom) ---
        left = ttk.Frame(paned)
        left.columnconfigure(0, weight=1)
        left.rowconfigure(0, weight=1)

        pool_frame = ttk.LabelFrame(left, text="Registered Sample Sheets", padding="6")
        pool_frame.grid(row=0, column=0, sticky='nsew')
        pool_frame.columnconfigure(0, weight=1)
        pool_frame.rowconfigure(0, weight=1)

        pool_cols = ("library_pool", "application")
        self._pool_tree = ttk.Treeview(pool_frame, columns=pool_cols, show="headings",
                                       selectmode="browse")
        self._pool_tree.heading("library_pool", text="Library Pool")
        self._pool_tree.heading("application", text="Application")
        self._pool_tree.column("library_pool", width=240, anchor=tk.W)
        self._pool_tree.column("application", width=180, anchor=tk.W)
        self._pool_tree.grid(row=0, column=0, sticky='nsew')

        pool_scroll = ttk.Scrollbar(pool_frame, orient=tk.VERTICAL,
                                    command=self._pool_tree.yview)
        pool_scroll.grid(row=0, column=1, sticky='ns')
        self._pool_tree.configure(yscrollcommand=pool_scroll.set)
        self._pool_tree.bind('<<TreeviewSelect>>', self._on_pool_selected)

        # Pool attributes. Read-only fields are shown as labels; editable
        # fields (destination + barcodes) are entries persisted via "Save
        # Changes". The Library Pool ID and CR0-ID are read-only because the
        # SampleDB library pool name cannot be changed after registration.
        attrs = ttk.LabelFrame(left, text="Pool Details", padding="6")
        attrs.grid(row=1, column=0, sticky='ew', pady=(6, 0))
        attrs.columnconfigure(1, weight=1)

        ttk.Label(attrs, text="Library Pool ID:").grid(row=0, column=0, sticky=tk.W, padx=(0, 4))
        self._attr_library_pool_id = ttk.Label(attrs, text="\u2014")
        self._attr_library_pool_id.grid(row=0, column=1, sticky=tk.W, pady=(0, 1))

        ttk.Label(attrs, text="CR0-ID:").grid(row=1, column=0, sticky=tk.W, padx=(0, 4), pady=(2, 0))
        self._attr_cr0id = ttk.Label(attrs, text="\u2014")
        self._attr_cr0id.grid(row=1, column=1, sticky=tk.W, pady=(2, 0))

        ttk.Label(attrs, text="Destination Tag:").grid(row=2, column=0, sticky=tk.W, padx=(0, 4), pady=(2, 0))
        self._edit_destination = ttk.Entry(attrs)
        self._edit_destination.grid(row=2, column=1, sticky='ew', pady=(2, 0))

        ttk.Label(attrs, text="Modifiers:").grid(row=3, column=0, sticky=tk.W, padx=(0, 4), pady=(2, 0))
        self._attr_modifiers = ttk.Label(attrs, text="\u2014")
        self._attr_modifiers.grid(row=3, column=1, sticky=tk.W, pady=(2, 0))

        ttk.Label(attrs, text="Workflow:").grid(row=4, column=0, sticky=tk.W, padx=(0, 4), pady=(2, 0))
        self._attr_workflow = ttk.Label(attrs, text="\u2014")
        self._attr_workflow.grid(row=4, column=1, sticky=tk.W, pady=(2, 0))

        ttk.Label(attrs, text="Seq Recipe:").grid(row=5, column=0, sticky=tk.W, padx=(0, 4), pady=(2, 0))
        self._attr_seq_recipe = ttk.Label(attrs, text="\u2014")
        self._attr_seq_recipe.grid(row=5, column=1, sticky=tk.W, pady=(2, 0))

        ttk.Label(attrs, text="Analysis Recipe:").grid(row=6, column=0, sticky=tk.W, padx=(0, 4), pady=(2, 0))
        self._attr_analysis_recipe = ttk.Label(attrs, text="\u2014")
        self._attr_analysis_recipe.grid(row=6, column=1, sticky=tk.W, pady=(2, 0))

        ttk.Label(attrs, text="Library Tube Barcode:").grid(row=7, column=0, sticky=tk.W, padx=(0, 4), pady=(2, 0))
        self._edit_library_tube = ttk.Entry(attrs)
        self._edit_library_tube.grid(row=7, column=1, sticky='ew', pady=(2, 0))

        ttk.Label(attrs, text="Sample Plate Barcode:").grid(row=8, column=0, sticky=tk.W, padx=(0, 4), pady=(2, 0))
        self._edit_plate_barcode = ttk.Entry(attrs)
        self._edit_plate_barcode.grid(row=8, column=1, sticky='ew', pady=(2, 0))

        ttk.Label(attrs, text="Sample Tube Barcode(s):").grid(row=9, column=0, sticky=tk.W, padx=(0, 4), pady=(2, 0))
        self._edit_sample_tubes = ttk.Entry(attrs)
        self._edit_sample_tubes.grid(row=9, column=1, sticky='ew', pady=(2, 0))

        # When viewing a "New" (unregistered) sheet, typing a barcode enables
        # the Register button.
        for entry in (self._edit_library_tube, self._edit_plate_barcode,
                      self._edit_sample_tubes):
            entry.bind('<KeyRelease>', self._on_barcode_changed)

        ttk.Label(
            attrs, text="Comma-separated for multiple sample tube barcodes.",
            foreground="gray", font=('TkDefaultFont', 8, 'italic')
        ).grid(row=10, column=1, sticky=tk.W)

        self._save_btn = ttk.Button(attrs, text="Save Changes",
                                    command=self._on_save_changes)
        self._save_btn.grid(row=11, column=0, columnspan=2, sticky=tk.E, pady=(6, 0))

        self._copy_btn = ttk.Button(attrs, text="Copy to Generator",
                                    command=self._on_copy_clicked)
        self._copy_btn.grid(row=11, column=0, sticky=tk.W, pady=(6, 0))

        paned.add(left, weight=1)

        # --- Right: selected pool's samples ---
        right = ttk.LabelFrame(paned, text="Samples", padding="6")
        right.columnconfigure(0, weight=1)
        right.rowconfigure(1, weight=1)

        self._detail_label = ttk.Label(right, text="Select a sample sheet to view its samples.",
                                       foreground="gray")
        self._detail_label.grid(row=0, column=0, columnspan=2, sticky=tk.W, pady=(0, 6))

        sample_cols = ("name", "indexId", "indexSequence", "application_type")
        self._sample_tree = ttk.Treeview(right, columns=sample_cols, show="headings")
        self._sample_tree.heading("name", text="Sample (ID@Library)")
        self._sample_tree.heading("indexId", text="Index ID")
        self._sample_tree.heading("indexSequence", text="Index Sequence")
        self._sample_tree.heading("application_type", text="App Type")
        self._sample_tree.column("name", width=200, anchor=tk.W)
        self._sample_tree.column("indexId", width=90, anchor=tk.W)
        self._sample_tree.column("indexSequence", width=150, anchor=tk.W)
        self._sample_tree.column("application_type", width=90, anchor=tk.W)
        self._sample_tree.grid(row=1, column=0, sticky='nsew')

        sample_scroll = ttk.Scrollbar(right, orient=tk.VERTICAL,
                                      command=self._sample_tree.yview)
        sample_scroll.grid(row=1, column=1, sticky='ns')
        self._sample_tree.configure(yscrollcommand=sample_scroll.set)

        paned.add(right, weight=2)

    def _build_status_bar(self):
        """Pagination controls and a status message line."""
        bar = ttk.Frame(self)
        bar.grid(row=3, column=0, sticky='ew', pady=(8, 0))

        self._prev_btn = ttk.Button(bar, text="\u2190 Prev", command=self._on_prev_page)
        self._prev_btn.pack(side=tk.LEFT)
        self._page_label = ttk.Label(bar, text="Page 0 / 0")
        self._page_label.pack(side=tk.LEFT, padx=8)
        self._next_btn = ttk.Button(bar, text="Next \u2192", command=self._on_next_page)
        self._next_btn.pack(side=tk.LEFT)

        self._status_label = ttk.Label(bar, text="Not connected.", foreground="gray")
        self._status_label.pack(side=tk.RIGHT)

    # ==================================================================
    # Enable/disable helpers
    # ==================================================================

    def _set_controls_enabled(self, enabled):
        """Enable or disable the search/pagination controls."""
        state = tk.NORMAL if enabled else tk.DISABLED
        for widget in (self._search_btn, self._refresh_btn,
                       self._prev_btn, self._next_btn, self._lookup_btn):
            widget.config(state=state)

    def _set_status(self, message, color="gray"):
        self._status_label.config(text=message, foreground=color)

    # ==================================================================
    # Connection
    # ==================================================================

    def _on_connect(self):
        """Authenticate and load the first page of library pools."""
        if self._loading:
            return

        url = self._url_entry.get().strip()
        email = self._email_entry.get().strip()
        password = self._pass_entry.get().strip()

        if not url:
            self._set_status("Please enter the SMDB base URL.", "red")
            return
        if not email or not password:
            self._set_status("Please enter both email and password.", "red")
            return

        # Persist URL/email and cache the password for this session.
        self._base_url = url
        self._set_smdb_url(url)
        self._set_smdb_email(email)
        self._set_password(password)

        self._page_number = 1
        self._load_pools(email=email, password=password, reconnect=True)

    # ==================================================================
    # Loading library pools
    # ==================================================================

    def _build_filters(self):
        """Build keyword filter args from the toolbar controls."""
        filters = {}
        search = self._search_entry.get().strip()
        if search:
            filters['library_pool'] = search
        if self._seqed_var.get() == "Yes":
            filters['is_seqed'] = True
        elif self._seqed_var.get() == "No":
            filters['is_seqed'] = False
        if self._analyzed_var.get() == "Yes":
            filters['is_analyzed'] = True
        elif self._analyzed_var.get() == "No":
            filters['is_analyzed'] = False
        return filters

    def _load_pools(self, *, email=None, password=None, reconnect=False):
        """Fetch the current page of library pools in a background thread."""
        if self._loading:
            return
        self._loading = True
        self._connect_btn.config(state=tk.DISABLED)
        self._set_controls_enabled(False)
        self._set_status("Loading\u2026")

        base_url = self._base_url
        page_number = self._page_number
        filters = self._build_filters()

        def _progress(msg):
            self.after(0, lambda m=msg: self._set_status(m))

        def _worker():
            if reconnect:
                result, token, error = (
                    library_pool_service.fetch_library_pools_with_login(
                        base_url, email, password,
                        progress_callback=_progress,
                        page_number=page_number, page_size=self.PAGE_SIZE,
                        **filters,
                    )
                )
                if token:
                    self._token = token
            else:
                result, error = library_pool_service.fetch_library_pools(
                    base_url, self._token,
                    page_number=page_number, page_size=self.PAGE_SIZE,
                    **filters,
                )
            self.after(0, lambda: self._on_pools_loaded(result, error))

        threading.Thread(target=_worker, daemon=True).start()

    def _on_pools_loaded(self, result, error):
        """Update the pool list (main thread)."""
        self._loading = False
        self._connect_btn.config(state=tk.NORMAL)

        if error:
            self._set_status(error, "red")
            self._set_controls_enabled(self._token is not None)
            return

        self._total = result.get('total', 0)
        pools = result.get('pools') or []

        # Clear and repopulate the pool list.
        self._pool_tree.delete(*self._pool_tree.get_children())
        self._pool_names.clear()
        for pool in pools:
            name = pool.get('libraryPool', '')
            application = self._format_application(pool)
            item_id = self._pool_tree.insert('', tk.END,
                                             values=(name, application))
            self._pool_names[item_id] = name

        # Clear the detail pane.
        self._sample_tree.delete(*self._sample_tree.get_children())
        self._detail_label.config(text="Select a sample sheet to view its samples.")
        self._reset_attributes()

        self._set_controls_enabled(True)
        self._update_page_label()
        self._set_status(
            f"Loaded {len(pools)} of {self._total} sample sheet(s).", "green")

    @staticmethod
    def _format_application(pool):
        """Combine application name + version for display."""
        application = pool.get('application') or ''
        version = pool.get('applicationVersion') or ''
        if application and version:
            return f"{application} ({version})"
        return application or version

    def _total_pages(self):
        if self._total <= 0:
            return 0
        return (self._total + self.PAGE_SIZE - 1) // self.PAGE_SIZE

    def _update_page_label(self):
        self._page_label.config(
            text=f"Page {self._page_number} / {max(self._total_pages(), 1)}")
        self._prev_btn.config(
            state=tk.NORMAL if self._page_number > 1 else tk.DISABLED)
        self._next_btn.config(
            state=tk.NORMAL if self._page_number < self._total_pages()
            else tk.DISABLED)

    # ==================================================================
    # Toolbar / pagination actions
    # ==================================================================

    def _on_search(self):
        if self._token is None:
            self._set_status("Connect to SampleDB first.", "red")
            return
        self._page_number = 1
        self._load_pools()

    def _on_refresh(self):
        if self._token is None:
            self._set_status("Connect to SampleDB first.", "red")
            return
        self._load_pools()

    def _on_prev_page(self):
        if self._token is None or self._page_number <= 1:
            return
        self._page_number -= 1
        self._load_pools()

    def _on_next_page(self):
        if self._token is None or self._page_number >= self._total_pages():
            return
        self._page_number += 1
        self._load_pools()

    # ==================================================================
    # Pool detail (samples)
    # ==================================================================

    def _on_pool_selected(self, _event=None):
        """Fetch and display the samples of the selected pool."""
        if self._loading:
            return
        selection = self._pool_tree.selection()
        if not selection:
            return
        pool_name = self._pool_names.get(selection[0])
        if not pool_name:
            return

        self._sample_tree.delete(*self._sample_tree.get_children())
        self._detail_label.config(
            text=f"Loading samples for '{pool_name}'\u2026", foreground="gray")
        self._reset_attributes()

        base_url = self._base_url
        token = self._token

        def _worker():
            pool, error = library_pool_service.fetch_pool_detail(
                base_url, token, pool_name)
            self.after(0, lambda: self._on_detail_loaded(pool_name, pool, error))

        threading.Thread(target=_worker, daemon=True).start()

    def _on_lookup_new(self):
        """Look up an uploaded ("New") sample sheet by filename and show it."""
        if self._loading:
            return
        if not self._token:
            self._set_status("Connect to SampleDB first.", "red")
            return
        sheet_name = self._lookup_entry.get().strip()
        if not sheet_name:
            self._set_status("Enter a sample sheet filename to look up.", "red")
            return

        # The library pool ID is the sample sheet filename without its
        # extension. The parse endpoint does not echo the name back, so use the
        # looked-up ID for both display and (later) registration.
        library_pool_id = sheet_name
        if '.' in library_pool_id:
            library_pool_id = library_pool_id.rsplit('.', 1)[0]

        # Clear any pool-list selection so the detail pane reflects the lookup.
        self._pool_tree.selection_remove(self._pool_tree.selection())
        self._sample_tree.delete(*self._sample_tree.get_children())
        self._reset_attributes()
        self._detail_label.config(
            text=f"Looking up '{library_pool_id}'\u2026", foreground="gray")

        base_url = self._base_url
        token = self._token

        def _worker():
            pool, error = library_pool_service.parse_sample_sheet(
                base_url, token, sheet_name)
            # The parsed sheet has no library pool name; fill it from the
            # looked-up ID so the detail pane and registration have one.
            if isinstance(pool, dict) and not (pool.get('libraryPool') or '').strip():
                pool['libraryPool'] = library_pool_id
            self.after(
                0, lambda: self._on_detail_loaded(library_pool_id, pool, error))

        threading.Thread(target=_worker, daemon=True).start()

    def _reset_attributes(self):
        """Clear the pool detail fields and disable saving."""
        self._current_pool = None
        self._is_new_sheet = False
        self._attr_library_pool_id.config(text="\u2014")
        self._attr_cr0id.config(text="\u2014")
        self._attr_modifiers.config(text="\u2014")
        self._attr_workflow.config(text="\u2014")
        self._attr_seq_recipe.config(text="\u2014")
        self._attr_analysis_recipe.config(text="\u2014")
        self._set_entry(self._edit_destination, "")
        self._set_entry(self._edit_library_tube, "")
        self._set_entry(self._edit_plate_barcode, "")
        self._set_entry(self._edit_sample_tubes, "")
        self._save_btn.config(text="Save Changes", command=self._on_save_changes,
                              state=tk.DISABLED)
        self._copy_btn.config(state=tk.DISABLED)

    @staticmethod
    def _set_entry(entry, value):
        """Replace an entry's contents with ``value``."""
        entry.delete(0, tk.END)
        if value:
            entry.insert(0, value)

    @staticmethod
    def _extract_cr0id(pool):
        """
        Resolve the CR0-ID for a pool.

        SampleDB has no dedicated CR0-ID field, so prefer an explicit value in
        ``globalAttributes`` when present, otherwise fall back to the CR0-ID
        prefix encoded in the library pool name (e.g. ``CR0-679_L1250-L1255``).
        """
        global_attrs = (pool or {}).get('globalAttributes') or {}
        for key in ('CR0ID', 'cr0id', 'CR0Id', 'cr0Id'):
            value = global_attrs.get(key)
            if value:
                return str(value).strip()

        name = (pool or {}).get('libraryPool') or ''
        match = re.match(r'^(CR0-?\d+)', name, re.IGNORECASE)
        if match:
            return match.group(1)
        return ''

    def _populate_attributes(self, pool):
        """Fill the CR0-ID, destination, and modifier labels from a pool."""
        global_attrs = (pool or {}).get('globalAttributes') or {}

        cr0id = self._extract_cr0id(pool)
        self._attr_cr0id.config(text=cr0id or "\u2014")

        destination = (global_attrs.get('destinationTag') or '').strip()
        self._set_entry(self._edit_destination, destination)

        modifiers = []
        if (pool or {}).get('max'):
            modifiers.append("UGSB5 (Max)")
        multiplier = ((pool or {}).get('applicationMultiplier') or '').strip()
        if multiplier:
            modifiers.append(multiplier)
        self._attr_modifiers.config(text=", ".join(modifiers) if modifiers else "None")

        self._populate_recipes_and_workflow(pool)
        self._populate_identifiers(pool)

    def _populate_identifiers(self, pool):
        """Fill the Library Pool ID label and editable barcode fields."""
        pool = pool or {}

        # The library pool name is the sample sheet filename. It cannot be
        # changed after registration, so it is shown read-only.
        library_pool_id = (pool.get('libraryPool') or '').strip()
        self._attr_library_pool_id.config(text=library_pool_id or "\u2014")

        self._set_entry(self._edit_library_tube,
                        (pool.get('libraryTubeBarcode') or '').strip())
        self._set_entry(self._edit_plate_barcode,
                        (pool.get('samplePlateBarcode') or '').strip())

        sample_tubes = pool.get('sampleTubeBarcodes') or []
        if isinstance(sample_tubes, (list, tuple)):
            tube_text = ", ".join(str(t).strip() for t in sample_tubes if str(t).strip())
        else:
            tube_text = str(sample_tubes).strip()
        self._set_entry(self._edit_sample_tubes, tube_text)

    def _populate_recipes_and_workflow(self, pool):
        """
        Fill the workflow (Free/Flex) and recipe labels.

        SampleDB application-based pools do not carry the sequencing/analysis
        recipe names or preamp workflow on the pool record, so resolve them from
        the locally loaded SMDB application data using the pool's application and
        version. Deprecated recipe-based pools expose the recipe names directly
        on the pool, so prefer those when present.
        """
        pool = pool or {}
        application = (pool.get('application') or '').strip()
        version = (pool.get('applicationVersion') or '').strip()
        dm = self._data_manager

        # Preamp workflow (Free/Flex) from SMDB application data.
        workflow = ''
        if dm is not None and application:
            if version:
                workflow = dm.application_version_workflows.get(
                    (application, version), '')
            if not workflow:
                workflow = dm.application_workflows.get(application, '')
        self._attr_workflow.config(
            text=workflow.capitalize() if workflow else "\u2014")

        # Sequencing recipe: prefer the deprecated pool field, else SMDB lookup.
        seq_recipe = str(pool.get('sequencingRecipeName') or '').strip()
        if not seq_recipe and dm is not None and application and version:
            seq_recipe = dm.application_version_seq_recipes.get(
                (application, version), '')
        self._attr_seq_recipe.config(text=seq_recipe or "\u2014")

        # Analysis recipe: prefer the deprecated pool field, else SMDB lookup.
        analysis_recipe = str(pool.get('analysisRecipeName') or '').strip()
        if not analysis_recipe and dm is not None and application and version:
            analysis_recipe = dm.application_version_analysis_recipes.get(
                (application, version), '')
        self._attr_analysis_recipe.config(text=analysis_recipe or "\u2014")

    def _on_detail_loaded(self, pool_name, pool, error):
        """Populate the samples tree for the selected pool (main thread)."""
        if error:
            self._detail_label.config(text=error, foreground="red")
            self._reset_attributes()
            return

        self._current_pool = pool or {}
        self._populate_attributes(pool)

        samples = (pool or {}).get('samples') or []
        self._sample_tree.delete(*self._sample_tree.get_children())
        for sample in samples:
            self._sample_tree.insert('', tk.END, values=(
                sample.get('name', ''),
                sample.get('indexId', ''),
                sample.get('indexSequence', ''),
                sample.get('application_type', ''),
            ))

        self._detail_label.config(
            text=f"'{pool_name}' \u2014 {len(samples)} sample(s).",
            foreground="black")
        # A registered pool has an internal id and can be updated via PUT
        # ("Save Changes"). An uploaded "New" sheet (fetched via the parse
        # endpoint) has no id: it can instead be registered via POST once a
        # barcode is added, so the same button becomes "Register".
        self._is_new_sheet = (pool or {}).get('id') is None
        if self._is_new_sheet:
            self._save_btn.config(text="Register", command=self._on_register_new)
            self._update_register_button_state()
        else:
            self._save_btn.config(text="Save Changes",
                                  command=self._on_save_changes, state=tk.NORMAL)
        self._copy_btn.config(state=tk.NORMAL)

    def _on_save_changes(self):
        """Persist edits to the selected pool's editable fields via PUT."""
        if self._loading or not self._current_pool:
            return

        # Start from the full pool fetched with full=true and mutate only the
        # editable fields, preserving all other required properties (id,
        # libraryPool, applicationMappingId, etc.).
        pool = dict(self._current_pool)
        pool['libraryTubeBarcode'] = self._edit_library_tube.get().strip()
        pool['samplePlateBarcode'] = self._edit_plate_barcode.get().strip()

        tubes_raw = self._edit_sample_tubes.get().strip()
        pool['sampleTubeBarcodes'] = [
            t.strip() for t in tubes_raw.split(',') if t.strip()
        ]

        global_attrs = dict(pool.get('globalAttributes') or {})
        destination = self._edit_destination.get().strip()
        if destination:
            global_attrs['destinationTag'] = destination
        else:
            global_attrs.pop('destinationTag', None)
        pool['globalAttributes'] = global_attrs

        pool_name = (pool.get('libraryPool') or '').strip()
        base_url = self._base_url
        token = self._token

        self._save_btn.config(state=tk.DISABLED)
        self._set_status(f"Saving changes to '{pool_name}'\u2026")

        def _worker():
            success, error = library_pool_service.update_library_pool(
                base_url, token, pool)
            self.after(0, lambda: self._on_save_done(pool, success, error))

        threading.Thread(target=_worker, daemon=True).start()

    def _on_save_done(self, pool, success, error):
        """Handle the result of a save (main thread)."""
        self._save_btn.config(state=tk.NORMAL)
        pool_name = (pool.get('libraryPool') or '').strip()
        if not success:
            self._set_status(error or "Failed to save changes.", "red")
            return
        self._current_pool = pool
        self._set_status(f"Saved changes to '{pool_name}'.", "green")

    # ==================================================================
    # Register a "New" sheet
    # ==================================================================

    def _has_any_barcode(self):
        """True when at least one barcode field has been filled in."""
        return any((
            self._edit_library_tube.get().strip(),
            self._edit_plate_barcode.get().strip(),
            self._edit_sample_tubes.get().strip(),
        ))

    def _on_barcode_changed(self, _event=None):
        """Re-evaluate the Register button when a barcode entry changes."""
        if self._is_new_sheet and not self._loading:
            self._update_register_button_state()

    def _update_register_button_state(self):
        """Enable Register only once a barcode field is provided."""
        self._save_btn.config(
            state=tk.NORMAL if self._has_any_barcode() else tk.DISABLED)

    def _on_register_new(self):
        """Register the currently displayed "New" sheet as a library pool."""
        if self._loading or not self._current_pool:
            return
        if not self._has_any_barcode():
            self._set_status(
                "Add a barcode (library tube, sample plate, or sample tube) "
                "to register this sheet.", "red")
            return

        pool = self._build_register_payload(self._current_pool)
        pool_name = (pool.get('libraryPool') or '').strip()
        base_url = self._base_url
        token = self._token

        self._loading = True
        self._save_btn.config(state=tk.DISABLED)
        self._set_status(f"Registering '{pool_name}'\u2026")

        def _worker():
            success, error = library_pool_service.register_library_pool(
                base_url, token, pool)
            self.after(0, lambda: self._on_register_done(pool, success, error))

        threading.Thread(target=_worker, daemon=True).start()

    def _build_register_payload(self, pool):
        """
        Build the POST body to register a parsed "New" sheet.

        Starts from the parsed pool (already in API format) and overlays the
        barcode and destination-tag edits entered in the Pool Details panel.
        """
        payload = dict(pool or {})

        library_tube = self._edit_library_tube.get().strip()
        if library_tube:
            payload['libraryTubeBarcode'] = library_tube
        else:
            payload.pop('libraryTubeBarcode', None)

        plate = self._edit_plate_barcode.get().strip()
        if plate:
            payload['samplePlateBarcode'] = plate
        else:
            payload.pop('samplePlateBarcode', None)

        tubes_raw = self._edit_sample_tubes.get().strip()
        tubes = [t.strip() for t in tubes_raw.split(',') if t.strip()]
        if tubes:
            payload['sampleTubeBarcodes'] = tubes
        else:
            payload.pop('sampleTubeBarcodes', None)

        global_attrs = dict(payload.get('globalAttributes') or {})
        destination = self._edit_destination.get().strip()
        if destination:
            global_attrs['destinationTag'] = destination
        else:
            global_attrs.pop('destinationTag', None)
        payload['globalAttributes'] = global_attrs

        return payload

    def _on_register_done(self, pool, success, error):
        """Handle the result of a registration (main thread)."""
        self._loading = False
        pool_name = (pool.get('libraryPool') or '').strip()
        if not success:
            self._set_status(error or "Failed to register sheet.", "red")
            self._update_register_button_state()
            return
        # The sheet is now a registered library pool. Re-fetch it so the detail
        # pane reflects its new id and switches the button back to "Save".
        self._set_status(
            f"Registered '{pool_name}' as a library pool.", "green")
        self._detail_label.config(
            text=f"Loading samples for '{pool_name}'\u2026", foreground="gray")
        base_url = self._base_url
        token = self._token

        def _worker():
            refreshed, fetch_error = library_pool_service.fetch_pool_detail(
                base_url, token, pool_name)
            self.after(
                0,
                lambda: self._on_detail_loaded(pool_name, refreshed, fetch_error))

        threading.Thread(target=_worker, daemon=True).start()

    # ==================================================================
    # Copy to generator
    # ==================================================================

    def _on_copy_clicked(self):
        """Send the selected pool's data to the Sample Sheet Generator tab."""
        if not self._current_pool or self._on_copy_to_generator is None:
            return
        global_data, samples = self._build_copy_payload(self._current_pool)
        self._on_copy_to_generator(global_data, samples)

    def _build_copy_payload(self, pool):
        """
        Map a SampleDB pool into (global_data, samples) for the generator.

        Returns a ``[Global]`` dict (application, baseline version, destination,
        CR0-ID, Max) and a list of sample dicts keyed by the generator's column
        names. The library tube / plate / sample-tube barcodes and recipes are
        intentionally not copied, as those are pool-specific identifiers.
        """
        pool = pool or {}
        global_attrs = pool.get('globalAttributes') or {}

        global_data = {}
        application = (pool.get('application') or '').strip()
        if application:
            global_data[GLOBAL_APPLICATION] = application
        version = (pool.get('applicationVersion') or '').strip()
        if version:
            global_data[GLOBAL_BASELINE] = version
        destination = (global_attrs.get('destinationTag') or '').strip()
        if destination:
            global_data[GLOBAL_DESTINATION] = destination
        cr0id = self._extract_cr0id(pool)
        if cr0id:
            global_data[GLOBAL_CR0ID] = cr0id
        if pool.get('max'):
            global_data[GLOBAL_MAX] = 'TRUE'

        samples = []
        for s in (pool.get('samples') or []):
            name = (s.get('name') or '').strip()
            # Pool sample names are "<Sample_ID>@<Library_name>".
            if '@' in name:
                sample_id, library = name.rsplit('@', 1)
            else:
                sample_id, library = name, ''
            row = {
                COL_SAMPLE_ID: sample_id.strip(),
                COL_LIBRARY_NAME: library.strip(),
                COL_BARCODE_NUM: str(s.get('indexId') or '').strip(),
                COL_BARCODE_SEQ: str(s.get('indexSequence') or '').strip(),
            }
            app_type = (s.get('application_type') or '').strip()
            if app_type:
                row[COL_APP_TYPE] = app_type
            samples.append(row)

        return global_data, samples

