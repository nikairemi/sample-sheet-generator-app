"""
ToggleField Widget
==================
A reusable "checkbox label + hideable input + description" row component.

Used for optional [Global] fields like destinationTag, baseline_version,
CR0ID, and output_signature.

Usage::

    field = ToggleField(parent, label="baseline_version:",
                        description="Specific Baseline Version",
                        default_enabled=False)
    field.grid(row=0, column=0, columnspan=3, sticky='we')
    # Later:
    if field.is_enabled():
        value = field.get_value()
"""

import tkinter as tk
from tkinter import ttk


class ToggleField(ttk.Frame):
    """
    A row containing:
      - A Checkbutton that toggles visibility of the input widget.
      - An input widget (Entry, Combobox, or None for pure-checkbox fields).
      - A description label.

    The caller can supply a pre-built ``widget`` or a ``widget_factory``
    callable that receives the parent frame and returns a widget.
    """

    def __init__(self, master, *, label, description="",
                 default_enabled=False, widget=None, widget_factory=None,
                 checkbox_only=False, **kwargs):
        """
        Args:
            master: Parent widget (should be a grid-managed container).
            label: Text shown on the Checkbutton.
            description: Help text displayed to the right.
            default_enabled: Initial checked state.
            widget: An already-created input widget to embed.
            widget_factory: ``callable(parent) -> widget`` — used if *widget*
                            is ``None`` and *checkbox_only* is ``False``.
            checkbox_only: If ``True``, no input widget is created — the
                           field is just a checkbox (e.g. "Enable Output
                           Signature").
        """
        super().__init__(master, **kwargs)
        self.columnconfigure(1, weight=0)
        self.columnconfigure(2, weight=1)

        # --- Enabled variable ---
        self.enabled_var = tk.BooleanVar(value=default_enabled)

        # --- Checkbox label (column 0) ---
        self._checkbox = ttk.Checkbutton(
            self, text=label, variable=self.enabled_var,
            command=self._on_toggle
        )
        self._checkbox.grid(row=0, column=0, sticky=tk.W)

        # --- Input widget (column 1) ---
        self._input_widget = None
        self._checkbox_only = checkbox_only

        if not checkbox_only:
            if widget is not None:
                self._input_widget = widget
            elif widget_factory is not None:
                self._input_widget = widget_factory(self)
            else:
                # Default: a plain Entry
                self._input_widget = ttk.Entry(self, width=30)

            self._input_widget.grid(row=0, column=1, sticky=tk.W, padx=(5, 0))
            if not default_enabled:
                self._input_widget.grid_remove()

        # --- Description (column 2) ---
        self._desc_label = ttk.Label(
            self, text=description, foreground="gray",
            font=('TkDefaultFont', 9, 'italic')
        )
        self._desc_label.grid(row=0, column=2, sticky=tk.W, padx=(10, 0))

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def is_enabled(self):
        """Return ``True`` if the checkbox is checked."""
        return self.enabled_var.get()

    def set_enabled(self, value: bool):
        """Programmatically check / uncheck and update visibility."""
        self.enabled_var.set(value)
        self._on_toggle()

    def get_value(self):
        """Return the current text content of the input widget."""
        if self._input_widget is None:
            return ''
        if isinstance(self._input_widget, ttk.Combobox):
            return self._input_widget.get()
        return self._input_widget.get()

    def set_value(self, text):
        """Set the text content of the input widget."""
        if self._input_widget is None:
            return
        if isinstance(self._input_widget, ttk.Combobox):
            self._input_widget.set(text)
        else:
            self._input_widget.delete(0, tk.END)
            self._input_widget.insert(0, text)

    def set_description(self, text):
        """Update the grey description label."""
        self._desc_label.config(text=text)

    @property
    def input_widget(self):
        """Direct access to the embedded widget (for Combobox-specific calls)."""
        return self._input_widget

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _on_toggle(self):
        if self._checkbox_only or self._input_widget is None:
            return
        if self.enabled_var.get():
            self._input_widget.grid()
        else:
            self._input_widget.grid_remove()
