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

import threading
import tkinter as tk
from tkinter import ttk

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
        get_smdb_url: callable() -> str, returns the saved SMDB base URL.
        get_smdb_email: callable() -> str, returns the saved UMA email.
        get_password: callable() -> str, returns the cached session password.
        set_password: callable(str), caches the password for the session.
        set_smdb_url: callable(str), persists an edited SMDB base URL.
        set_smdb_email: callable(str), persists an edited UMA email.
    """

    PAGE_SIZE = 50

    def __init__(self, master, *, get_smdb_url=None, get_smdb_email=None,
                 get_password=None, set_password=None,
                 set_smdb_url=None, set_smdb_email=None, **kwargs):
        super().__init__(master, padding="10", **kwargs)

        self._get_smdb_url = get_smdb_url or (lambda: '')
        self._get_smdb_email = get_smdb_email or (lambda: '')
        self._get_password = get_password or (lambda: '')
        self._set_password = set_password or (lambda _pw: None)
        self._set_smdb_url = set_smdb_url or (lambda _u: None)
        self._set_smdb_email = set_smdb_email or (lambda _e: None)

        # Connection state
        self._token = None
        self._base_url = ''
        self._page_number = 1
        self._total = 0
        self._loading = False
        self._pool_names = {}  # tree item id -> library pool name

        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)

        self._build_connection_bar()
        self._build_toolbar()
        self._build_main_area()
        self._build_status_bar()

        self._set_controls_enabled(False)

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
        bar = ttk.Frame(self)
        bar.grid(row=1, column=0, sticky='ew', pady=(0, 8))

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

    def _build_main_area(self):
        """Left: pool list. Right: selected pool's samples."""
        paned = ttk.PanedWindow(self, orient=tk.HORIZONTAL)
        paned.grid(row=2, column=0, sticky='nsew')

        # --- Left: library pool list ---
        left = ttk.LabelFrame(paned, text="Registered Sample Sheets", padding="6")
        left.columnconfigure(0, weight=1)
        left.rowconfigure(0, weight=1)

        pool_cols = ("library_pool", "application")
        self._pool_tree = ttk.Treeview(left, columns=pool_cols, show="headings",
                                       selectmode="browse")
        self._pool_tree.heading("library_pool", text="Library Pool")
        self._pool_tree.heading("application", text="Application")
        self._pool_tree.column("library_pool", width=240, anchor=tk.W)
        self._pool_tree.column("application", width=180, anchor=tk.W)
        self._pool_tree.grid(row=0, column=0, sticky='nsew')

        pool_scroll = ttk.Scrollbar(left, orient=tk.VERTICAL,
                                    command=self._pool_tree.yview)
        pool_scroll.grid(row=0, column=1, sticky='ns')
        self._pool_tree.configure(yscrollcommand=pool_scroll.set)
        self._pool_tree.bind('<<TreeviewSelect>>', self._on_pool_selected)

        paned.add(left, weight=1)

        # --- Right: selected pool detail (samples) ---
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
                       self._prev_btn, self._next_btn):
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

        base_url = self._base_url
        token = self._token

        def _worker():
            pool, error = library_pool_service.fetch_pool_detail(
                base_url, token, pool_name)
            self.after(0, lambda: self._on_detail_loaded(pool_name, pool, error))

        threading.Thread(target=_worker, daemon=True).start()

    def _on_detail_loaded(self, pool_name, pool, error):
        """Populate the samples tree for the selected pool (main thread)."""
        if error:
            self._detail_label.config(text=error, foreground="red")
            return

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
