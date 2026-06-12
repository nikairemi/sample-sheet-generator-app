"""
Recipe Viewer Panel
===================
A viewer for Ultima Genomics sequencing recipes stored in SampleDB. Connects to
the SampleDB REST API, lists installed sequencing recipes with a live filter,
and shows a selected recipe's contents in a structured table (with row-type
classification) and as raw JSON.

The panel is **read-only** by default: it lists, views, classifies, and
exports/imports recipes. The single write operation — toggling a recipe's
archive state — is gated behind a password re-entry prompt.

It reuses the SMDB base URL and UMA email/password from the generator's shared
settings (via the supplied accessor callables) so the user only connects once
across all tabs. All network calls run in background daemon threads; UI updates
are marshalled back to the Tk main thread via ``self.after``.

Author: Nika Iremadze
"""

import json
import pathlib
import threading
import tkinter as tk
from tkinter import ttk, messagebox, filedialog

from ..services import recipe_service
from ..services.recipe_classification import (
    classify_recipe,
    extract_recipe_rows,
    ROW_TYPE_COLORS,
    ROW_TYPE_LABELS,
)


class RecipeViewerSection(ttk.Frame):
    """
    The Recipe Viewer tab.

    Reuses the SMDB base URL and UMA email/password from the generator's
    settings (via the supplied accessor callables) so the user only needs to
    connect once. The password is cached in app memory via ``set_password`` for
    the session (never written to disk).

    Args:
        master: Parent widget (the Recipe Viewer notebook tab frame).
        get_smdb_url: callable() -> str, returns the saved SMDB base URL.
        get_smdb_email: callable() -> str, returns the saved UMA email.
        get_password: callable() -> str, returns the cached session password.
        set_password: callable(str), caches the password for the session.
        set_smdb_url: callable(str), persists an edited SMDB base URL.
        set_smdb_email: callable(str), persists an edited UMA email.
    """

    def __init__(self, master, *, get_smdb_url=None, get_smdb_email=None,
                 get_password=None, set_password=None, set_smdb_url=None,
                 set_smdb_email=None, **kwargs):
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
        self._loading = False
        self._recipes_cache = {}  # name -> recipe dict
        self._viewer_rows = []    # extracted rows for the currently shown recipe

        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        self._build_connection_bar()
        self._build_main_area()
        self._build_status_bar()

        self._set_controls_enabled(False)

    # ==================================================================
    # Public API
    # ==================================================================

    def prefill_credentials(self):
        """Refresh the URL/email/password fields from the shared accessors.

        Called when the tab is shown so values restored from settings (which
        load after this panel is constructed) appear in the form. Fields the
        user has already edited are left as-is.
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

    def _build_main_area(self):
        """Left: recipe list + actions. Right: recipe viewer (table + JSON)."""
        paned = ttk.PanedWindow(self, orient=tk.HORIZONTAL)
        paned.grid(row=1, column=0, sticky='nsew')

        # --- Left: recipe list + action buttons ---
        left = ttk.Frame(paned)
        left.columnconfigure(0, weight=1)
        left.rowconfigure(1, weight=1)

        # Filter row
        filter_row = ttk.Frame(left)
        filter_row.grid(row=0, column=0, sticky='ew', pady=(0, 4))
        ttk.Label(filter_row, text="Filter:").pack(side=tk.LEFT)
        self._filter_var = tk.StringVar()
        self._filter_var.trace_add("write", lambda *_: self._filter_tree())
        ttk.Entry(filter_row, textvariable=self._filter_var).pack(
            side=tk.LEFT, padx=(6, 4), fill=tk.X, expand=True)
        ttk.Button(filter_row, text="\u2715", width=2,
                   command=lambda: self._filter_var.set("")).pack(side=tk.LEFT)

        # Recipe list
        list_frame = ttk.LabelFrame(left, text="Sequencing Recipes", padding="6")
        list_frame.grid(row=1, column=0, sticky='nsew')
        list_frame.columnconfigure(0, weight=1)
        list_frame.rowconfigure(0, weight=1)

        recipe_cols = ("name", "status")
        self._recipe_tree = ttk.Treeview(list_frame, columns=recipe_cols,
                                         show="headings", selectmode="browse")
        self._recipe_tree.heading("name", text="Recipe Name")
        self._recipe_tree.heading("status", text="Status")
        self._recipe_tree.column("name", width=240, anchor=tk.W)
        self._recipe_tree.column("status", width=80, anchor=tk.CENTER)
        self._recipe_tree.grid(row=0, column=0, sticky='nsew')
        self._recipe_tree.bind('<<TreeviewSelect>>', self._on_recipe_selected)
        self._recipe_tree.bind('<Double-1>', lambda _e: self._on_view_recipe())
        self._recipe_tree.tag_configure("archived", foreground="gray")
        self._recipe_tree.tag_configure("active", foreground="black")

        recipe_scroll = ttk.Scrollbar(list_frame, orient=tk.VERTICAL,
                                      command=self._recipe_tree.yview)
        recipe_scroll.grid(row=0, column=1, sticky='ns')
        self._recipe_tree.configure(yscrollcommand=recipe_scroll.set)

        # Action buttons
        btn_frame = ttk.Frame(left)
        btn_frame.grid(row=2, column=0, sticky='ew', pady=(6, 0))
        self._view_btn = ttk.Button(btn_frame, text="View Recipe",
                                    command=self._on_view_recipe)
        self._view_btn.pack(side=tk.LEFT, padx=(0, 4))
        self._export_btn = ttk.Button(btn_frame, text="Export (.txt)",
                                      command=self._on_export_recipe)
        self._export_btn.pack(side=tk.LEFT, padx=(0, 4))
        self._import_btn = ttk.Button(btn_frame, text="Import (.txt)",
                                      command=self._on_import_recipe)
        self._import_btn.pack(side=tk.LEFT, padx=(0, 4))
        self._archive_btn = ttk.Button(btn_frame, text="Toggle Archive\u2026",
                                       command=self._on_toggle_archive)
        self._archive_btn.pack(side=tk.LEFT)

        paned.add(left, weight=1)

        # --- Right: recipe viewer ---
        right = ttk.Frame(paned)
        right.columnconfigure(0, weight=1)
        right.rowconfigure(2, weight=1)

        self._viewer_title_var = tk.StringVar(value="No recipe loaded")
        ttk.Label(right, textvariable=self._viewer_title_var,
                  font=("TkDefaultFont", 13, "bold")).grid(
            row=0, column=0, sticky=tk.W, padx=8, pady=(6, 2))

        self._viewer_summary_var = tk.StringVar(value="")
        ttk.Label(right, textvariable=self._viewer_summary_var,
                  foreground="#444444", wraplength=600, justify=tk.LEFT).grid(
            row=1, column=0, sticky=tk.W, padx=8, pady=(0, 4))

        self._viewer_nb = ttk.Notebook(right)
        self._viewer_nb.grid(row=2, column=0, sticky='nsew', padx=8, pady=(0, 8))
        self._viewer_nb.bind('<<NotebookTabChanged>>', self._on_viewer_tab_changed)

        self._build_table_tab()
        self._build_raw_json_tab()

        paned.add(right, weight=2)

    def _build_table_tab(self):
        """Recipe Table tab: table on top, full-protocol detail pane below."""
        table_frame = ttk.Frame(self._viewer_nb)
        self._viewer_nb.add(table_frame, text=" Recipe Table ")

        table_paned = ttk.PanedWindow(table_frame, orient=tk.VERTICAL)
        table_paned.pack(fill=tk.BOTH, expand=True)

        tree_container = ttk.Frame(table_paned)
        table_paned.add(tree_container, weight=3)

        detail_frame = ttk.LabelFrame(table_paned, text="Full Flow Protocol (selected row)")
        table_paned.add(detail_frame, weight=1)
        self._protocol_detail = tk.Text(
            detail_frame, wrap=tk.WORD, height=6, font=("Courier", 10),
            state=tk.DISABLED, borderwidth=1, relief=tk.SUNKEN,
        )
        self._protocol_detail.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        detail_sb = ttk.Scrollbar(detail_frame, orient=tk.VERTICAL,
                                  command=self._protocol_detail.yview)
        self._protocol_detail.configure(yscrollcommand=detail_sb.set)
        detail_sb.pack(side=tk.RIGHT, fill=tk.Y)

        table_cols = ("row", "type", "cycles", "flow_order", "flow_protocol")
        self._recipe_table = ttk.Treeview(
            tree_container, columns=table_cols, show="headings", selectmode="browse",
        )
        self._recipe_table.heading("row", text="#")
        self._recipe_table.heading("type", text="Type")
        self._recipe_table.heading("cycles", text="Cycles")
        self._recipe_table.heading("flow_order", text="Flow Order")
        self._recipe_table.heading("flow_protocol", text="Flow Protocol")
        self._recipe_table.column("row", width=35, anchor=tk.CENTER, stretch=False)
        self._recipe_table.column("type", width=110, anchor=tk.W, stretch=False)
        self._recipe_table.column("cycles", width=50, anchor=tk.CENTER, stretch=False)
        self._recipe_table.column("flow_order", width=75, anchor=tk.CENTER, stretch=False)
        self._recipe_table.column("flow_protocol", width=1200, anchor=tk.W, stretch=False)

        table_sb = ttk.Scrollbar(tree_container, orient=tk.VERTICAL,
                                 command=self._recipe_table.yview)
        table_sb.pack(side=tk.RIGHT, fill=tk.Y)
        table_xsb = ttk.Scrollbar(tree_container, orient=tk.HORIZONTAL,
                                  command=self._recipe_table.xview)
        table_xsb.pack(side=tk.BOTTOM, fill=tk.X)
        self._recipe_table.configure(yscrollcommand=table_sb.set,
                                     xscrollcommand=table_xsb.set)
        self._recipe_table.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self._recipe_table.bind('<<TreeviewSelect>>', self._on_table_row_select)

        for tag, color in ROW_TYPE_COLORS.items():
            self._recipe_table.tag_configure(tag, foreground=color)

    def _build_raw_json_tab(self):
        """Raw JSON tab: full API response with a search box."""
        raw_frame = ttk.Frame(self._viewer_nb)
        self._viewer_nb.add(raw_frame, text=" Raw JSON ")

        search_row = ttk.Frame(raw_frame)
        search_row.pack(fill=tk.X, pady=(4, 2), padx=4)
        ttk.Label(search_row, text="Search:").pack(side=tk.LEFT)
        self._search_var = tk.StringVar()
        self._search_var.trace_add("write", lambda *_: self._highlight_search())
        ttk.Entry(search_row, textvariable=self._search_var, width=30).pack(
            side=tk.LEFT, padx=(4, 0))

        self._raw_text = tk.Text(
            raw_frame, wrap=tk.WORD, font=("Courier", 11), state=tk.DISABLED,
            borderwidth=1, relief=tk.SUNKEN,
        )
        self._raw_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        raw_sb = ttk.Scrollbar(raw_frame, orient=tk.VERTICAL,
                               command=self._raw_text.yview)
        self._raw_text.configure(yscrollcommand=raw_sb.set)
        raw_sb.pack(side=tk.RIGHT, fill=tk.Y)
        self._raw_text.tag_configure("match", background="#FFFF00")
        self._raw_text.tag_configure("field", foreground="#0055AA",
                                     font=("Courier", 11, "bold"))

    def _build_status_bar(self):
        """Status message line."""
        bar = ttk.Frame(self)
        bar.grid(row=2, column=0, sticky='ew', pady=(8, 0))
        self._status_label = ttk.Label(bar, text="Not connected.", foreground="gray")
        self._status_label.pack(side=tk.RIGHT)

    # ==================================================================
    # Enable/disable + status helpers
    # ==================================================================

    def _set_controls_enabled(self, enabled):
        state = tk.NORMAL if enabled else tk.DISABLED
        for widget in (self._view_btn, self._export_btn,
                       self._import_btn, self._archive_btn):
            widget.config(state=state)

    def _set_status(self, message, color="gray"):
        self._status_label.config(text=message, foreground=color)

    def _set_busy(self, busy):
        self._connect_btn.config(state=tk.DISABLED if busy else tk.NORMAL)
        self._set_controls_enabled(not busy and bool(self._token))
        if busy:
            self._set_status("Working\u2026")

    # ==================================================================
    # Connection
    # ==================================================================

    def _on_connect(self):
        """Authenticate and load the list of sequencing recipes."""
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

        self._base_url = url
        self._set_smdb_url(url)
        self._set_smdb_email(email)
        self._set_password(password)

        self._loading = True
        self._set_busy(True)

        def _progress(msg):
            self.after(0, lambda m=msg: self._set_status(m))

        def _worker():
            recipes, token, error = recipe_service.list_recipes_with_login(
                url, email, password, progress_callback=_progress)

            def _done():
                self._loading = False
                if error:
                    self._token = None
                    self._set_busy(False)
                    self._set_controls_enabled(False)
                    self._set_status(error, "red")
                    messagebox.showerror("Connection Error", error)
                    return
                self._token = token
                self._populate_tree(recipes or [])
                self._set_busy(False)
                self._set_status(
                    f"Loaded {len(recipes or [])} recipes.", "green")

            self.after(0, _done)

        threading.Thread(target=_worker, daemon=True).start()

    # ==================================================================
    # Recipe list
    # ==================================================================

    def _populate_tree(self, recipes):
        self._recipes_cache.clear()
        for r in recipes:
            name = r.get("name", "")
            if name:
                self._recipes_cache[name] = r
        self._filter_tree()

    def _filter_tree(self):
        query = self._filter_var.get().strip().lower()
        self._recipe_tree.delete(*self._recipe_tree.get_children())
        for name, r in sorted(self._recipes_cache.items(), key=lambda x: x[0].lower()):
            if query and query not in name.lower():
                continue
            status = "Archived" if r.get("isArchived") else "Active"
            tag = "archived" if r.get("isArchived") else "active"
            self._recipe_tree.insert("", tk.END, values=(name, status), tags=(tag,))

    def _selected_recipe_name(self):
        sel = self._recipe_tree.selection()
        if not sel:
            return None
        return self._recipe_tree.item(sel[0], "values")[0]

    def _on_recipe_selected(self, _event=None):
        # Selection alone does not load; View/Double-click loads the viewer.
        pass

    # ==================================================================
    # View recipe
    # ==================================================================

    def _on_view_recipe(self):
        name = self._selected_recipe_name()
        if not name:
            self._set_status("Select a recipe to view.", "red")
            return
        recipe = self._recipes_cache.get(name)
        if recipe is None:
            self._set_status(f"Recipe '{name}' is not loaded.", "red")
            return
        self._show_recipe_in_viewer(recipe)

    def _show_recipe_in_viewer(self, recipe):
        name = recipe.get("name", "Unnamed Recipe")
        self._viewer_title_var.set(name)

        # --- Raw JSON tab ---
        self._raw_text.config(state=tk.NORMAL)
        self._raw_text.delete("1.0", tk.END)
        for key, value in recipe.items():
            tag_start = self._raw_text.index("end-1c")
            self._raw_text.insert(tk.END, f"{key}: ")
            self._raw_text.tag_add("field", tag_start, self._raw_text.index("end-1c"))
            if isinstance(value, (dict, list)):
                formatted = json.dumps(value, indent=4)
                self._raw_text.insert(tk.END, "\n")
                for sub in formatted.splitlines():
                    self._raw_text.insert(tk.END, f"    {sub}\n")
            else:
                self._raw_text.insert(tk.END, f"{value}\n")
        self._raw_text.config(state=tk.DISABLED)

        # --- Recipe Table tab ---
        self._recipe_table.delete(*self._recipe_table.get_children())
        rows = extract_recipe_rows(recipe)
        self._viewer_rows = rows or []
        self._clear_protocol_detail()

        if rows:
            info = classify_recipe(rows)
            row_types = info["row_classifications"]

            summary_parts = [f"Type: {info['type_detail']}"]
            if info.get("polish_detail"):
                summary_parts.append(f"Polish Details: {info['polish_detail']}")
            if info.get("polish_bell_curve"):
                summary_parts.append(f"Dark T distribution: [{info['polish_bell_curve']}]")
            summary_parts.append(f"Platform: {info['platform']}")
            summary_parts.append(f"Dark Skip: {info['adapter_name']}")
            if info["adapter_sequence"]:
                summary_parts.append(f"Adapter Seq: {info['adapter_sequence']}")
            summary_parts.append(f"Cycles: {info['cycle_allocation']}")
            self._viewer_summary_var.set("\n".join(summary_parts))

            for i, r in enumerate(rows):
                rtype = row_types[i] if i < len(row_types) else "imaging"
                type_label = ROW_TYPE_LABELS.get(rtype, rtype)
                self._recipe_table.insert(
                    "", tk.END,
                    values=(
                        i + 1,
                        type_label,
                        r.get("numberOfCycles", ""),
                        r.get("flowOrder", ""),
                        r.get("flowProtocol", ""),
                    ),
                    tags=(rtype,),
                )
        else:
            self._viewer_summary_var.set(
                "Recipe table data not found in API response. Check the Raw JSON tab.")

        self._viewer_nb.select(0)
        self._search_var.set("")

    # ==================================================================
    # Full Flow Protocol detail pane
    # ==================================================================

    def _clear_protocol_detail(self):
        self._protocol_detail.config(state=tk.NORMAL)
        self._protocol_detail.delete("1.0", tk.END)
        self._protocol_detail.config(state=tk.DISABLED)

    def _on_table_row_select(self, _event=None):
        sel = self._recipe_table.selection()
        if not sel:
            return
        index = self._recipe_table.index(sel[0])
        if index >= len(self._viewer_rows):
            return
        protocol = str(self._viewer_rows[index].get("flowProtocol", ""))
        self._protocol_detail.config(state=tk.NORMAL)
        self._protocol_detail.delete("1.0", tk.END)
        self._protocol_detail.insert("1.0", protocol)
        self._protocol_detail.config(state=tk.DISABLED)

    # ==================================================================
    # Raw JSON search
    # ==================================================================

    def _on_viewer_tab_changed(self, _event=None):
        selected = self._viewer_nb.index(self._viewer_nb.select())
        if selected != 1:  # 1 = Raw JSON tab
            self._search_var.set("")
            self._raw_text.tag_remove("match", "1.0", tk.END)

    def _highlight_search(self):
        self._raw_text.tag_remove("match", "1.0", tk.END)
        query = self._search_var.get().strip()
        if not query:
            return
        start = "1.0"
        while True:
            pos = self._raw_text.search(query, start, stopindex=tk.END, nocase=True)
            if not pos:
                break
            end = f"{pos}+{len(query)}c"
            self._raw_text.tag_add("match", pos, end)
            start = end
        first = self._raw_text.tag_ranges("match")
        if first:
            self._raw_text.see(first[0])

    # ==================================================================
    # Export / Import .txt
    # ==================================================================

    def _on_export_recipe(self):
        name = self._selected_recipe_name()
        if not name:
            self._set_status("Select a recipe to export.", "red")
            return
        recipe = self._recipes_cache.get(name)
        if recipe is None:
            self._set_status(f"Recipe '{name}' is not loaded.", "red")
            return

        safe_name = "".join(c if c.isalnum() or c in " _-" else "_" for c in name)
        path = filedialog.asksaveasfilename(
            defaultextension=".txt",
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")],
            initialfile=f"{safe_name}.txt",
            title="Save Recipe As",
        )
        if not path:
            return

        rows = extract_recipe_rows(recipe)
        contents = recipe_service.build_recipe_txt(recipe, rows)
        try:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(contents)
            self._set_status(f"Recipe exported to {path}", "green")
        except OSError as exc:
            messagebox.showerror("File Error", f"Could not write file:\n{exc}")

    def _on_import_recipe(self):
        path = filedialog.askopenfilename(
            title="Open Recipe File",
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")],
        )
        if not path:
            return
        recipe, error = recipe_service.parse_recipe_txt(path)
        if error:
            messagebox.showerror("Import Error", error)
            return
        self._show_recipe_in_viewer(recipe)
        self._set_status(f"Imported recipe from {pathlib.Path(path).name}", "green")

    # ==================================================================
    # Toggle archive (password-protected write)
    # ==================================================================

    def _on_toggle_archive(self):
        """Toggle a recipe's archive state, gated behind a password prompt."""
        if not self._token:
            self._set_status("Connect to SampleDB first.", "red")
            return
        name = self._selected_recipe_name()
        if not name:
            self._set_status("Select a recipe to archive/unarchive.", "red")
            return

        recipe = self._recipes_cache.get(name, {})
        is_archived = recipe.get("isArchived", False)
        action = "unarchive" if is_archived else "archive"

        password = self._prompt_password(name, action)
        if password is None:
            return  # cancelled

        url = self._base_url
        email = self._email_entry.get().strip()

        self._loading = True
        self._set_busy(True)

        def _progress(msg):
            self.after(0, lambda m=msg: self._set_status(m))

        def _worker():
            new_archived, error = recipe_service.toggle_archive(
                url, email, password, name, progress_callback=_progress)

            def _done():
                self._loading = False
                if error:
                    self._set_busy(False)
                    self._set_status(error, "red")
                    messagebox.showerror("Error", error)
                    return
                # Update the cache and refresh the tree.
                if name in self._recipes_cache:
                    self._recipes_cache[name]["isArchived"] = new_archived
                self._filter_tree()
                state = "archived" if new_archived else "unarchived"
                self._set_busy(False)
                self._set_status(f"Recipe '{name}' is now {state}.", "green")
                messagebox.showinfo("Success", f"Recipe '{name}' is now {state}.")

            self.after(0, _done)

        threading.Thread(target=_worker, daemon=True).start()

    def _prompt_password(self, recipe_name, action):
        """Modal password prompt to confirm a write operation.

        Returns the entered password, or None if cancelled.
        """
        dialog = tk.Toplevel(self)
        dialog.title("Confirm Archive Change")
        dialog.transient(self.winfo_toplevel())
        dialog.resizable(False, False)
        dialog.grab_set()

        result = {"password": None}

        frame = ttk.Frame(dialog, padding="16")
        frame.pack(fill=tk.BOTH, expand=True)

        ttk.Label(
            frame,
            text=f"Re-enter your password to {action} recipe:\n'{recipe_name}'",
            justify=tk.LEFT, wraplength=320,
        ).grid(row=0, column=0, columnspan=2, sticky=tk.W, pady=(0, 10))

        ttk.Label(frame, text="Password:").grid(row=1, column=0, sticky=tk.W, padx=(0, 6))
        pass_var = tk.StringVar()
        pass_entry = ttk.Entry(frame, textvariable=pass_var, show="*", width=28)
        pass_entry.grid(row=1, column=1, sticky='ew', pady=2)
        pass_entry.focus_set()

        btn_row = ttk.Frame(frame)
        btn_row.grid(row=2, column=0, columnspan=2, sticky=tk.E, pady=(12, 0))

        def _confirm(_event=None):
            pw = pass_var.get().strip()
            if not pw:
                return
            result["password"] = pw
            dialog.destroy()

        def _cancel(_event=None):
            dialog.destroy()

        ttk.Button(btn_row, text="Cancel", command=_cancel).pack(side=tk.RIGHT, padx=(6, 0))
        ttk.Button(btn_row, text="Confirm", command=_confirm).pack(side=tk.RIGHT)
        pass_entry.bind('<Return>', _confirm)
        dialog.bind('<Escape>', _cancel)

        self.winfo_toplevel().wait_window(dialog)
        return result["password"]
