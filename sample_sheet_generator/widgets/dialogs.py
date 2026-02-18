"""
Dialog Widgets
==============
Reusable dialog base class and concrete dialogs used by the app.
"""

import tkinter as tk
from tkinter import ttk, messagebox
import threading

from .autocomplete_combobox import AutocompleteCombobox


class CenteredDialog(tk.Toplevel):
    """
    A modal dialog that automatically centres itself on screen.

    Subclass and override ``body(parent)`` to populate contents,
    and ``buttonbox(parent)`` to customise the bottom button row.
    """

    def __init__(self, master, title="", width=450, height=220, **kwargs):
        super().__init__(master, **kwargs)
        self.title(title)
        self.geometry(f"{width}x{height}")
        self.transient(master)
        self.grab_set()

        self.update_idletasks()
        # Center relative to parent window, not primary screen
        if master is not None:
            parent_x = master.winfo_rootx()
            parent_y = master.winfo_rooty()
            parent_w = master.winfo_width()
            parent_h = master.winfo_height()
            x = parent_x + (parent_w // 2) - (self.winfo_width() // 2)
            y = parent_y + (parent_h // 2) - (self.winfo_height() // 2)
            self.geometry(f"+{x}+{y}")
        else:
            # Fallback to screen center
            x = (self.winfo_screenwidth() // 2) - (self.winfo_width() // 2)
            y = (self.winfo_screenheight() // 2) - (self.winfo_height() // 2)
            self.geometry(f"+{x}+{y}")

        self.result = None

    def wait_for_close(self):
        """Block until the dialog is closed (like a simple modal)."""
        self.wait_window(self)
        return self.result


class SMDBDownloadDialog(CenteredDialog):
    """
    Dialog that collects SMDB credentials and kicks off a background download.

    Args:
        master: Parent window.
        initial_url: Pre-filled SMDB base URL.
        download_callback: ``callable(email, password, url, progress_fn) -> (success, msg)``
            — executed in a background thread.
        on_success: ``callable()`` — invoked on the main thread after a
            successful download.
    """

    def __init__(self, master, *, initial_url='',
                 download_callback=None, on_success=None):
        super().__init__(master, title="Download Applications from SMDB",
                         width=480, height=260)
        self._download_callback = download_callback
        self._on_success = on_success

        form = ttk.Frame(self, padding="20")
        form.grid(row=0, column=0, sticky='nsew')

        ttk.Label(form, text="SMDB Base URL:").grid(row=0, column=0, sticky=tk.W, pady=5)
        self._url_entry = ttk.Entry(form, width=35)
        self._url_entry.insert(0, initial_url)
        self._url_entry.grid(row=0, column=1, pady=5, padx=(10, 0))

        ttk.Label(form, text="UMA Email:").grid(row=1, column=0, sticky=tk.W, pady=5)
        self._email_entry = ttk.Entry(form, width=35)
        self._email_entry.grid(row=1, column=1, pady=5, padx=(10, 0))

        ttk.Label(form, text="Password:").grid(row=2, column=0, sticky=tk.W, pady=5)
        self._pass_entry = ttk.Entry(form, width=35, show="*")
        self._pass_entry.grid(row=2, column=1, pady=5, padx=(10, 0))

        self._status_label = ttk.Label(
            form, text="", foreground="gray",
            font=('TkDefaultFont', 9, 'italic')
        )
        self._status_label.grid(row=4, column=0, columnspan=2, pady=(10, 0))

        self._download_btn = ttk.Button(form, text="Download",
                                        command=self._do_download)
        self._download_btn.grid(row=3, column=0, columnspan=2, pady=10)

    def _do_download(self):
        """Validate inputs, then run the download in a background thread."""
        email = self._email_entry.get().strip()
        password = self._pass_entry.get().strip()
        smdb_url = self._url_entry.get().strip()

        # Require all three fields
        if not email or not password:
            self._status_label.config(text="Please enter both email and password.",
                                      foreground="red")
            return
        if not smdb_url:
            self._status_label.config(text="Please enter the SMDB base URL.",
                                      foreground="red")
            return

        # Save the URL so it can be persisted in settings
        self.result = {'url': smdb_url}

        # Show progress and disable button to prevent double-clicks
        self._status_label.config(text="Downloading\u2026 (this may take a minute)",
                                  foreground="gray")
        self.update_idletasks()
        self._download_btn.config(state='disabled')

        def _worker():
            def _progress(msg):
                self.after(0, lambda m=msg: self._status_label.config(text=m))

            success, message = self._download_callback(
                email, password, smdb_url, _progress
            )

            def _finish():
                if success:
                    self._status_label.config(text=message, foreground="green")
                    if self._on_success:
                        self._on_success()
                else:
                    self._status_label.config(text=message, foreground="red")
                self._download_btn.config(state='normal')

            self.after(0, _finish)

        threading.Thread(target=_worker, daemon=True).start()


class CustomColumnDialog(CenteredDialog):
    """
    Dialog for adding a user-defined optional column.

    On success ``self.result`` contains::

        {'name': str, 'type': str, 'options': list|None}
    """

    def __init__(self, master, *, existing_names=None):
        super().__init__(master, title="Add Custom Column",
                         width=450, height=220)
        self._existing_names = set(existing_names or [])

        form = ttk.Frame(self, padding="20")
        form.grid(row=0, column=0, sticky='nsew')

        ttk.Label(form, text="Column Name:").grid(row=0, column=0, sticky=tk.W, pady=5)
        self._name_entry = ttk.Entry(form, width=30)
        self._name_entry.grid(row=0, column=1, pady=5, padx=(10, 0))

        ttk.Label(form, text="Column Type:").grid(row=1, column=0, sticky=tk.W, pady=5)
        self._type_var = tk.StringVar(value="text")
        self._type_dropdown = ttk.Combobox(
            form, textvariable=self._type_var,
            values=["text", "dropdown", "checkbox"], width=27, state='readonly'
        )
        self._type_dropdown.grid(row=1, column=1, pady=5, padx=(10, 0))

        ttk.Label(form, text="Options (for dropdown, comma-separated):").grid(
            row=2, column=0, columnspan=2, sticky=tk.W, pady=5
        )
        self._options_entry = ttk.Entry(form, width=40)
        self._options_entry.grid(row=3, column=0, columnspan=2, pady=5)

        btn_frame = ttk.Frame(self, padding="10")
        btn_frame.grid(row=1, column=0, sticky='ew')

        ttk.Button(btn_frame, text="Add", command=self._save).pack(side=tk.RIGHT, padx=5)
        ttk.Button(btn_frame, text="Cancel", command=self.destroy).pack(side=tk.RIGHT, padx=5)

    def _save(self):
        """Validate inputs and store result dict, then close."""
        name = self._name_entry.get().strip()
        col_type = self._type_var.get()
        options_text = self._options_entry.get().strip()

        if not name:
            messagebox.showwarning("Validation Error", "Column name is required.")
            return
        if name in self._existing_names:
            messagebox.showwarning("Column Exists", f"Column '{name}' already exists.")
            return

        options = None
        if col_type == "dropdown" and options_text:
            options = [o.strip() for o in options_text.split(',')]

        self.result = {'name': name, 'type': col_type, 'options': options}
        self.destroy()
