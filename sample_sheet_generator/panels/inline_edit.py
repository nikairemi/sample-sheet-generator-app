"""
Inline Edit Manager
===================
Handles double-click inline editing, checkbox toggling, and multi-select
editing inside a ttk.Treeview.

This is the most complex UI subsystem in the app — isolating it here
keeps the SamplesSection panel focused on layout.
"""

import tkinter as tk
from collections import deque
from tkinter import ttk, messagebox

from ..widgets.autocomplete_combobox import AutocompleteCombobox
from ..services.sample_service import validate_sample_id, validate_library_name
from ..constants import MAX_UNDO_DEPTH, CHECK_ON, CHECK_OFF, COL_SELECT, COL_SAMPLE_ID, COL_LIBRARY_NAME, COL_BARCODE_NUM, COL_BARCODE_SEQ, CORE_COLUMNS


class InlineEditManager:
    """
    Manages inline editing for a ``ttk.Treeview``.

    Attach to a tree via ``bind_tree(tree, root)`` after construction.

    Args:
        data_manager: ``DataManager`` instance (for barcode lookup).
        get_optional_columns: ``callable() -> list[dict]`` returning current
            optional column definitions.
        get_samples: ``callable() -> list[dict]`` returning the backing
            sample data list (mutated in-place on edits).
        on_edit_complete: ``callable()`` invoked after each cell edit
            (used to trigger duplicate re-check, etc.).
    """

    def __init__(self, data_manager, *,
                 get_optional_columns, get_samples, on_edit_complete=None):
        self.data_manager = data_manager
        self._get_optional_columns = get_optional_columns
        self._get_samples = get_samples
        self._on_edit_complete = on_edit_complete

        self._tree = None
        self._root = None
        self._inline_editor = None
        self._undo_stack = deque(maxlen=MAX_UNDO_DEPTH)
        self._redo_stack = deque(maxlen=MAX_UNDO_DEPTH)

    def bind_tree(self, tree, root):
        """Wire up click, double-click, Escape, and dismiss bindings."""
        self._tree = tree
        self._root = root

        # Single click: toggle checkbox or dismiss editor
        tree.bind('<ButtonPress-1>', self._on_tree_button_press)
        # Double click: start inline editing on the cell
        tree.bind('<Double-Button-1>', self._on_tree_double_click)
        # Ctrl+V: handled by SamplesSection (paste_samples)
        tree.bind('<Control-v>', lambda e: None)
        # Escape: cancel any active inline editor
        root.bind('<Escape>', self._cancel_inline_edit)
        # Click outside editor: dismiss it
        root.bind('<Button-1>', self._on_root_click, add='+')

    # ==================================================================
    # Checkbox helpers
    # ==================================================================

    def toggle_check(self, item):
        values = list(self._tree.item(item)['values'])
        values[0] = CHECK_OFF if str(values[0]) == CHECK_ON else CHECK_ON
        self._tree.item(item, values=tuple(values))

    def get_checked_items(self):
        checked = []
        for item in self._tree.get_children():
            vals = self._tree.item(item)['values']
            if vals and str(vals[0]) == CHECK_ON:
                checked.append(item)
        return checked

    def select_all(self):
        for item in self._tree.get_children():
            vals = list(self._tree.item(item)['values'])
            vals[0] = CHECK_ON
            self._tree.item(item, values=tuple(vals))

    def deselect_all(self):
        for item in self._tree.get_children():
            vals = list(self._tree.item(item)['values'])
            vals[0] = CHECK_OFF
            self._tree.item(item, values=tuple(vals))

    # ==================================================================
    # Inline-editor lifecycle
    # ==================================================================

    def _destroy_inline_editor(self):
        if self._inline_editor is not None:
            try:
                self._inline_editor.destroy()
            except Exception:
                pass
            self._inline_editor = None

    def _cancel_inline_edit(self, event=None):
        self._destroy_inline_editor()

    # ==================================================================
    # Event handlers
    # ==================================================================

    def _on_tree_button_press(self, event):
        """Handle single click: toggle checkbox in Select column,
        or dismiss any open inline editor."""
        # If an inline editor is open, check whether we clicked on it
        if self._inline_editor is not None:
            try:
                if self._inline_editor.winfo_exists():
                    ex = self._inline_editor.winfo_rootx()
                    ey = self._inline_editor.winfo_rooty()
                    ew = self._inline_editor.winfo_width()
                    eh = self._inline_editor.winfo_height()
                    if (ex <= event.x_root <= ex + ew
                            and ey <= event.y_root <= ey + eh):
                        return
            except Exception:
                pass
            self._destroy_inline_editor()

        region = self._tree.identify_region(event.x, event.y)
        if region == 'cell':
            col_id = self._tree.identify_column(event.x)
            if col_id == '#1':  # Select column
                item = self._tree.identify_row(event.y)
                if item:
                    self.toggle_check(item)
                return "break"
        self._tree.focus_set()

    def _on_root_click(self, event):
        """Dismiss inline editor when clicking anywhere outside of it."""
        if self._inline_editor is None:
            return
        try:
            if not self._inline_editor.winfo_exists():
                self._inline_editor = None
                return
            widget = event.widget
            if widget is self._inline_editor:
                return
            try:
                if str(widget).startswith(str(self._inline_editor)):
                    return
            except Exception:
                pass
            ex = self._inline_editor.winfo_rootx()
            ey = self._inline_editor.winfo_rooty()
            ew = self._inline_editor.winfo_width()
            eh = self._inline_editor.winfo_height()
            if (ex <= event.x_root <= ex + ew
                    and ey <= event.y_root <= ey + eh):
                return
            self._destroy_inline_editor()
        except Exception:
            self._destroy_inline_editor()

    # ------------------------------------------------------------------

    def _on_tree_double_click(self, event):
        """Launch an inline editor on the double-clicked cell."""
        region = self._tree.identify_region(event.x, event.y)
        if region != 'cell':
            return

        self._cancel_inline_edit()

        # Determine which column was clicked
        column_id = self._tree.identify_column(event.x)
        item = self._tree.identify_row(event.y)
        if not item or not column_id:
            return

        col_index = int(column_id.replace('#', '')) - 1
        columns = list(self._tree['columns'])
        if col_index < 0 or col_index >= len(columns):
            return

        col_name = columns[col_index]
        # Don't allow editing the checkbox column or the auto-filled sequence
        if col_name in (COL_SELECT, COL_BARCODE_SEQ):
            return

        # Base columns can't be bulk-edited (each row must be unique)
        is_base = col_name in CORE_COLUMNS

        # If the clicked row is checked, edit ALL checked rows at once
        checked = self.get_checked_items()
        selected_items = checked if item in checked else [item]
        is_multi = len(selected_items) > 1

        # Block multi-edit on base columns
        if is_multi and is_base:
            messagebox.showinfo(
                "Multi-Edit",
                f"'{col_name}' cannot be bulk-edited because each row "
                "must have unique values.\n\n"
                "Multi-edit is only available for optional columns.")
            return

        # Get the cell's bounding box for positioning the editor widget
        bbox = self._tree.bbox(item, column_id)
        if not bbox:
            return
        x, y, width, height = bbox

        current_values = list(self._tree.item(item)['values'])
        current_value = (str(current_values[col_index])
                         if col_index < len(current_values) else '')

        # Decide editor type: combobox, checkbox, or plain text entry
        editor_type = 'entry'
        options = None

        if col_name == COL_BARCODE_NUM:
            # Barcode column always uses a dropdown of known barcodes
            editor_type = 'combobox'
            options = list(self.data_manager.get_active_barcodes().keys())
        else:
            # Check if this optional column has a specific type
            for col in self._get_optional_columns():
                if col['name'] == col_name:
                    if col['type'] == 'dropdown':
                        editor_type = 'combobox'
                        options = col['options'] or []
                    elif col['type'] == 'checkbox':
                        editor_type = 'checkbox'
                    break

        # --- Checkbox columns: toggle immediately, no editor widget needed ---
        if editor_type == 'checkbox':
            new_val = '' if current_value == 'TRUE' else 'TRUE'
            targets = (selected_items if is_multi and not is_base
                       else [item])
            self._save_undo(targets)
            for t in targets:
                vals = list(self._tree.item(t)['values'])
                if col_index < len(vals):
                    vals[col_index] = new_val
                    self._tree.item(t, values=tuple(vals))
                    self._sync(t, col_index, new_val)
            return "break"

        # --- Combobox or text entry: create an overlay widget on the cell ---
        if editor_type == 'combobox':
            editor = self._create_combobox_editor(
                item, col_index, col_name, columns,
                selected_items, is_multi, is_base,
                options, current_value)
        else:
            editor = self._create_entry_editor(
                item, col_index, col_name,
                selected_items, is_multi, is_base,
                current_value)

        editor.place(x=x, y=y, width=width, height=height)
        editor.focus_set()
        self._inline_editor = editor
        return "break"

    # ------------------------------------------------------------------
    # Editor factories
    # ------------------------------------------------------------------

    def _create_combobox_editor(self, item, col_index, col_name, columns,
                                selected_items, is_multi, is_base,
                                options, current_value):
        """Create a dropdown editor overlaid on the cell."""
        var = tk.StringVar(value=current_value)
        editor = AutocompleteCombobox(self._tree, values=options)
        editor.set(current_value)
        editor.configure(textvariable=var)

        def on_select(e):
            """Apply the selected dropdown value to all target rows."""
            new_val = var.get()
            if new_val not in options:
                return
            targets = (selected_items if is_multi and not is_base
                       else [item])
            self._save_undo(targets)
            for t in targets:
                t_vals = list(self._tree.item(t)['values'])
                # Auto-fill barcode sequence when barcode num changes
                if col_name == COL_BARCODE_NUM:
                    seq = None
                    if new_val in self.data_manager.barcodes:
                        seq = self.data_manager.barcodes[new_val]
                    elif new_val in self.data_manager.barcodes_internal:
                        seq = self.data_manager.barcodes_internal[new_val]
                    
                    if seq is not None:
                        seq_idx = (columns.index(COL_BARCODE_SEQ)
                                   if COL_BARCODE_SEQ in columns
                                   else -1)
                        if seq_idx >= 0:
                            t_vals[seq_idx] = seq
                            self._sync(t, seq_idx, seq)
                t_vals[col_index] = new_val
                self._tree.item(t, values=tuple(t_vals))
                self._sync(t, col_index, new_val)
            self._destroy_inline_editor()
            if self._on_edit_complete:
                self._on_edit_complete()

        def on_return(e):
            new_val = var.get().strip()
            if new_val in options:
                on_select(e)
            elif col_name == COL_BARCODE_NUM and new_val in self.data_manager.barcodes:
                # Typed value matches a known barcode but wasn't selected via
                # the dropdown — treat it as a valid selection so the sequence
                # is still auto-filled correctly.
                var.set(new_val)
                on_select(e)

        editor.bind('<<ComboboxSelected>>', on_select)
        editor.bind('<Return>', on_return)
        return editor

    def _create_entry_editor(self, item, col_index, col_name,
                             selected_items, is_multi, is_base,
                             current_value):
        """Create a plain text entry editor overlaid on the cell."""
        editor = ttk.Entry(self._tree)
        editor.insert(0, current_value)
        editor.select_range(0, tk.END)

        def on_confirm(e=None):
            new_val = editor.get().strip()
            if col_name == COL_SAMPLE_ID and new_val:
                if not validate_sample_id(new_val):
                    messagebox.showwarning(
                        "Validation Error",
                        "Sample_ID can only contain letters, numbers, "
                        "hyphens (-), underscores (_), and periods (.).")
                    return
            elif col_name == COL_LIBRARY_NAME and new_val:
                if not validate_library_name(new_val):
                    messagebox.showwarning(
                        "Validation Error",
                        "Library_name can only contain letters, numbers, "
                        "hyphens (-), underscores (_), and periods (.).")
                    return
            targets = (selected_items if is_multi and not is_base
                       else [item])
            self._save_undo(targets)
            for t in targets:
                t_vals = list(self._tree.item(t)['values'])
                t_vals[col_index] = new_val
                self._tree.item(t, values=tuple(t_vals))
                self._sync(t, col_index, new_val)
            self._destroy_inline_editor()
            if self._on_edit_complete:
                self._on_edit_complete()

        editor.bind('<Return>', on_confirm)
        editor.bind('<FocusOut>', on_confirm)
        editor.bind('<Tab>', lambda e: (
            on_confirm(),
            self._edit_next_cell(item, col_index),
        ))
        return editor

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _save_undo(self, targets):
        """Snapshot tree values and sample dicts for the given items
        so they can be restored by ``undo()``."""
        snapshots = []
        samples = self._get_samples()
        for t in targets:
            idx = self._tree.index(t)
            tree_vals = tuple(self._tree.item(t)['values'])
            sample_copy = dict(samples[idx]) if idx < len(samples) else {}
            snapshots.append((t, idx, tree_vals, sample_copy))
        self._undo_stack.append({'type': 'edit', 'snapshots': snapshots})
        self._redo_stack.clear()  # new action invalidates redo history

    def push_add_undo(self, items):
        """Record that *items* (tree item IDs) were just inserted,
        so ``undo()`` can remove them."""
        self._undo_stack.append({'type': 'add', 'items': list(items)})
        self._redo_stack.clear()  # new action invalidates redo history

    def push_remove_undo(self, removed_rows):
        """Record that rows were just removed so ``undo()`` can re-insert them.

        Args:
            removed_rows: list of (index, tree_values_tuple, sample_dict_copy)
                          in ascending index order.
        """
        self._undo_stack.append({'type': 'remove', 'rows': list(removed_rows)})
        self._redo_stack.clear()

    def undo(self):
        """Revert the most recent action. Returns True if undone."""
        if not self._undo_stack:
            return False
        entry = self._undo_stack.pop()

        if entry['type'] == 'add':
            # Snapshot the rows being removed so redo can re-insert them
            redo_rows = []
            samples = self._get_samples()
            for item in entry['items']:
                try:
                    idx = self._tree.index(item)
                    tree_vals = tuple(self._tree.item(item)['values'])
                    sample_copy = dict(samples[idx]) if idx < len(samples) else {}
                    redo_rows.append((idx, tree_vals, sample_copy))
                except Exception:
                    continue
            # Remove the items that were added (reverse order for index safety)
            for item in reversed(entry['items']):
                try:
                    idx = self._tree.index(item)
                    self._tree.delete(item)
                    if idx < len(samples):
                        samples.pop(idx)
                except Exception:
                    continue
            self._redo_stack.append({'type': 'add', 'rows': redo_rows})
        elif entry['type'] == 'remove':
            # Re-insert the rows that were removed
            samples = self._get_samples()
            new_items = []
            for (idx, tree_vals, sample_copy) in entry['rows']:
                item_id = self._tree.insert('', idx, values=tree_vals)
                samples.insert(idx, dict(sample_copy))
                new_items.append(item_id)
            self._redo_stack.append({'type': 'remove', 'items': new_items})
        else:
            # Snapshot current state for redo before restoring
            redo_snapshots = []
            samples = self._get_samples()
            for (item, idx, _old_vals, _old_sample) in entry['snapshots']:
                try:
                    cur_vals = tuple(self._tree.item(item)['values'])
                    cur_sample = dict(samples[idx]) if idx < len(samples) else {}
                    redo_snapshots.append((item, idx, cur_vals, cur_sample))
                except Exception:
                    continue
            # Restore old values
            for (item, idx, old_vals, old_sample) in entry['snapshots']:
                try:
                    self._tree.item(item, values=old_vals)
                except Exception:
                    continue
                if idx < len(samples):
                    samples[idx].clear()
                    samples[idx].update(old_sample)
            self._redo_stack.append({'type': 'edit', 'snapshots': redo_snapshots})

        if self._on_edit_complete:
            self._on_edit_complete()
        return True

    def redo(self):
        """Re-apply the most recently undone action. Returns True if redone."""
        if not self._redo_stack:
            return False
        entry = self._redo_stack.pop()

        if entry['type'] == 'add':
            # Re-insert the rows that were removed by undo
            samples = self._get_samples()
            new_items = []
            for (idx, tree_vals, sample_copy) in entry['rows']:
                item_id = self._tree.insert('', idx, values=tree_vals)
                samples.insert(idx, dict(sample_copy))
                new_items.append(item_id)
            # Push back onto undo stack so it can be undone again
            self._undo_stack.append({'type': 'add', 'items': new_items})
        elif entry['type'] == 'remove':
            # Redo a removal: snapshot rows then delete them
            samples = self._get_samples()
            undo_rows = []
            for item in entry['items']:
                try:
                    idx = self._tree.index(item)
                    tree_vals = tuple(self._tree.item(item)['values'])
                    sample_copy = dict(samples[idx]) if idx < len(samples) else {}
                    undo_rows.append((idx, tree_vals, sample_copy))
                except Exception:
                    continue
            for item in reversed(entry['items']):
                try:
                    idx = self._tree.index(item)
                    self._tree.delete(item)
                    if idx < len(samples):
                        samples.pop(idx)
                except Exception:
                    continue
            self._undo_stack.append({'type': 'remove', 'rows': undo_rows})
        else:
            # Snapshot current state for undo before applying redo
            undo_snapshots = []
            samples = self._get_samples()
            for (item, idx, _new_vals, _new_sample) in entry['snapshots']:
                try:
                    cur_vals = tuple(self._tree.item(item)['values'])
                    cur_sample = dict(samples[idx]) if idx < len(samples) else {}
                    undo_snapshots.append((item, idx, cur_vals, cur_sample))
                except Exception:
                    continue
            # Apply the redo values
            for (item, idx, new_vals, new_sample) in entry['snapshots']:
                try:
                    self._tree.item(item, values=new_vals)
                except Exception:
                    continue
                if idx < len(samples):
                    samples[idx].clear()
                    samples[idx].update(new_sample)
            self._undo_stack.append({'type': 'edit', 'snapshots': undo_snapshots})

        if self._on_edit_complete:
            self._on_edit_complete()
        return True

    @property
    def can_undo(self):
        return bool(self._undo_stack)

    def _sync(self, item, col_index, new_value):
        """Write a cell change back to the backing samples list."""
        idx = self._tree.index(item)
        samples = self._get_samples()
        if idx >= len(samples):
            return
        columns = list(self._tree['columns'])
        col_name = columns[col_index]
        if col_name == 'Select':
            return
        samples[idx][col_name] = new_value

    def _edit_next_cell(self, item, col_index):
        """Move the inline editor to the next cell (Tab key navigation)."""
        columns = list(self._tree['columns'])
        next_col = col_index + 1
        if next_col >= len(columns):
            children = self._tree.get_children()
            cur_idx = list(children).index(item)
            if cur_idx + 1 < len(children):
                next_item = children[cur_idx + 1]
                self._root.after(
                    50, lambda: self._start_inline_edit(next_item, 1))
            return
        self._root.after(50, lambda: self._start_inline_edit(item, next_col))

    def _start_inline_edit(self, item, col_index):
        """Programmatically trigger inline editing on a specific cell
        by simulating a double-click event at the cell's position."""
        column_id = f'#{col_index + 1}'
        bbox = self._tree.bbox(item, column_id)
        if not bbox:
            return
        x, y, *_ = bbox

        class _FakeEvent:
            pass

        evt = _FakeEvent()
        evt.x = x + 5
        evt.y = y + 5
        self._on_tree_double_click(evt)
