"""
AutocompleteCombobox Widget
============================
A ttk.Combobox subclass with a custom autocomplete popup.
Typing filters the dropdown list in real-time using a floating Listbox.

Usage::

    combo = AutocompleteCombobox(parent, values=["Apple", "Banana", "Cherry"])
    combo.pack()
"""

import tkinter as tk
from tkinter import ttk


class AutocompleteCombobox(ttk.Combobox):
    """
    A Combobox that shows a floating autocomplete popup as the user types.

    The popup is a borderless Toplevel containing a Listbox.  It filters
    the *all_values* list based on the current text and lets the user
    navigate with Up/Down arrows and confirm with Enter or mouse click.
    """

    def __init__(self, master=None, values=None, **kwargs):
        """
        Args:
            master: Parent widget.
            values: Initial list of selectable values.
            **kwargs: Forwarded to ``ttk.Combobox``.
        """
        super().__init__(master, **kwargs)
        self._ac_all_values = list(values or [])
        self._ac_popup = None

        # Override state so the user can type freely
        self.configure(state='normal')

        if values:
            self['values'] = self._ac_all_values

        # Bind events
        self.bind('<KeyRelease>', self._on_key)
        self.bind('<<ComboboxSelected>>', self._on_select, add='+')
        self.bind('<FocusOut>', self._on_focus_out)

    # ------------------------------------------------------------------
    # Public helpers
    # ------------------------------------------------------------------

    def set_completion_list(self, values):
        """Replace the completion list at runtime."""
        self._ac_all_values = list(values)
        self['values'] = self._ac_all_values

    # ------------------------------------------------------------------
    # Popup management
    # ------------------------------------------------------------------

    def _show_popup(self, filtered):
        """Show or update the autocomplete Listbox popup."""
        popup = self._ac_popup
        if popup is not None and popup.winfo_exists():
            lb = popup._listbox
            lb.delete(0, tk.END)
            for item in filtered:
                lb.insert(tk.END, item)
            return

        popup = tk.Toplevel(self)
        popup.wm_overrideredirect(True)
        popup.wm_attributes('-topmost', True)
        self._ac_popup = popup

        lb = tk.Listbox(popup, height=min(10, len(filtered)), width=40,
                        selectmode=tk.SINGLE, activestyle='dotbox')
        lb.pack(fill=tk.BOTH, expand=True)
        popup._listbox = lb

        for item in filtered:
            lb.insert(tk.END, item)

        self._reposition_popup()

        def _on_lb_click(e):
            sel = lb.curselection()
            if sel:
                value = lb.get(sel[0])
                self.set(value)
                self.event_generate('<<ComboboxSelected>>')
                self._hide_popup()
                self.icursor(tk.END)
                # On macOS, destroying an overrideredirect Toplevel doesn't
                # automatically return focus to the parent window, causing the
                # UI to appear frozen. Force focus back to the main window first,
                # then move it to this widget.
                self.winfo_toplevel().focus_force()
                self.after(10, self.focus_set)

        lb.bind('<ButtonRelease-1>', _on_lb_click)

    def _reposition_popup(self):
        """Position the popup directly below the combobox."""
        popup = self._ac_popup
        if popup is None or not popup.winfo_exists():
            return
        try:
            x = self.winfo_rootx()
            y = self.winfo_rooty() + self.winfo_height()
            w = self.winfo_width()
            popup.wm_geometry(
                f"{w}x{min(200, len(self._ac_all_values) * 20)}+{x}+{y}"
            )
        except Exception:
            pass

    def _hide_popup(self):
        """Destroy the autocomplete popup."""
        popup = self._ac_popup
        if popup is not None:
            try:
                popup.destroy()
            except Exception:
                pass
            self._ac_popup = None

    # ------------------------------------------------------------------
    # Event handlers
    # ------------------------------------------------------------------

    def _on_key(self, event):
        """Handle every key release — filter popup, navigate, or confirm."""

        # Ignore modifier keys that don't change text
        if event.keysym in ('Shift_L', 'Shift_R', 'Control_L', 'Control_R',
                            'Alt_L', 'Alt_R', 'Caps_Lock'):
            return

        # Escape dismisses the popup without selecting
        if event.keysym == 'Escape':
            self._hide_popup()
            return

        # Enter confirms the highlighted popup item
        if event.keysym == 'Return':
            popup = self._ac_popup
            if popup and popup.winfo_exists():
                lb = popup._listbox
                sel = lb.curselection()
                if sel:
                    self.set(lb.get(sel[0]))
                    self.event_generate('<<ComboboxSelected>>')
                self._hide_popup()
                self.winfo_toplevel().focus_force()
                self.after(10, self.focus_set)
            return

        # Down arrow moves selection down in popup (or opens it)
        if event.keysym == 'Down':
            popup = self._ac_popup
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
            # No popup open — show full unfiltered list
            self._show_popup(self._ac_all_values)
            return

        # Up arrow moves selection up in popup
        if event.keysym == 'Up':
            popup = self._ac_popup
            if popup and popup.winfo_exists():
                lb = popup._listbox
                sel = lb.curselection()
                if sel:
                    prev_idx = max(sel[0] - 1, 0)
                    lb.selection_clear(0, tk.END)
                    lb.selection_set(prev_idx)
                    lb.see(prev_idx)
            return

        # Tab moves focus to next widget — close popup
        if event.keysym == 'Tab':
            self._hide_popup()
            return

        # Any other key: filter the list by what the user has typed so far
        typed = self.get()
        if not typed.strip():
            filtered = self._ac_all_values  # show all values when empty
        else:
            # Case-insensitive substring match
            filtered = [v for v in self._ac_all_values
                        if typed.strip().lower() in v.lower()]
            if not filtered:
                filtered = self._ac_all_values  # fall back to full list

        self['values'] = filtered
        self._show_popup(filtered)

    def _on_select(self, _event):
        """Reset the values list when a selection is made via the built-in dropdown."""
        self['values'] = self._ac_all_values
        self._hide_popup()

    def _on_focus_out(self, _event):
        """Delay popup dismissal so a listbox click can register first."""
        self.after(200, self._check_focus_for_popup)

    def _check_focus_for_popup(self):
        """Close popup only if focus has truly left both the combobox and popup."""
        try:
            focused = self.focus_get()
            popup = self._ac_popup
            if popup and popup.winfo_exists():
                if focused and str(focused).startswith(str(popup)):
                    return
            self._hide_popup()
        except Exception:
            self._hide_popup()
