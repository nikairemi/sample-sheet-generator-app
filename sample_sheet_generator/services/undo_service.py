"""
Undo/Redo Service
=================
Generic undo/redo stack implementation for reversible operations.

Provides a reusable ``UndoRedoStack`` class that can be used by any
component needing undo/redo functionality.

Design Principles:
    - The stack stores arbitrary dicts - structure is caller-defined
    - Stack depth is capped to prevent unbounded memory growth
    - New actions automatically clear the redo history
    - Thread-safe for single-threaded GUI applications (uses deque)

Usage Example:
    stack = UndoRedoStack(max_depth=50)
    
    # User edits a cell - save old state
    stack.push({'type': 'edit', 'old_value': 'foo', 'new_value': 'bar'})
    
    # User presses Ctrl+Z
    if stack.can_undo:
        entry = stack.pop_undo()
        restore_state(entry['old_value'])
        stack.push_redo(entry)  # Allow Ctrl+Y to redo
    
    # User presses Ctrl+Y
    if stack.can_redo:
        entry = stack.pop_redo()
        apply_state(entry['new_value'])
        stack.push_undo_for_redo(entry)  # Allow subsequent undo

Author: Nika Iremadze
Date: February 20, 2026
"""

from collections import deque
from typing import Any, Callable, Optional

from ..constants import MAX_UNDO_DEPTH


# =============================================================================
# UNDO/REDO STACK CLASS
# =============================================================================

class UndoRedoStack:
    """
    A generic undo/redo stack with configurable max depth.

    Usage:
        stack = UndoRedoStack()
        stack.push({'type': 'edit', 'data': old_value})
        ...
        if stack.can_undo:
            entry = stack.undo()
            # Restore state from entry, then:
            stack.push_redo({'type': 'edit', 'data': current_value})

    The stack stores arbitrary dicts. The caller is responsible for
    interpreting the dict structure and performing the actual undo/redo.
    """

    def __init__(self, max_depth: int = MAX_UNDO_DEPTH):
        """
        Initialize the undo/redo stacks.

        Args:
            max_depth: Maximum number of entries to keep in each stack.
                       Oldest entries are automatically discarded when
                       the limit is exceeded. Default is 50 (from constants).
        """
        # Use deque with maxlen for automatic oldest-entry removal
        self._undo_stack: deque = deque(maxlen=max_depth)
        self._redo_stack: deque = deque(maxlen=max_depth)
        self._max_depth = max_depth

    # -------------------------------------------------------------------------
    # Properties for checking stack state
    # -------------------------------------------------------------------------

    @property
    def can_undo(self) -> bool:
        """Return True if there are entries available to undo."""
        return len(self._undo_stack) > 0

    @property
    def can_redo(self) -> bool:
        """Return True if there are entries available to redo."""
        return len(self._redo_stack) > 0

    @property
    def undo_count(self) -> int:
        """Return the number of undo entries."""
        return len(self._undo_stack)

    @property
    def redo_count(self) -> int:
        """Return the number of redo entries."""
        return len(self._redo_stack)

    # -------------------------------------------------------------------------
    # Push operations - adding entries to stacks
    # -------------------------------------------------------------------------

    def push(self, entry: dict) -> None:
        """
        Push an entry onto the undo stack.

        IMPORTANT: This clears the redo stack because new actions
        invalidate the redo history. This is standard undo/redo behavior.

        Args:
            entry: Dict containing undo data. Structure is caller-defined.
                   Typically includes 'type' and state snapshot data.
        """
        self._undo_stack.append(entry)
        self._redo_stack.clear()  # New action invalidates redo history

    def push_redo(self, entry: dict) -> None:
        """
        Push an entry onto the redo stack.

        Called after performing an undo to allow redoing the action.
        This does NOT clear the undo stack.

        Args:
            entry: Dict containing redo data. Structure is caller-defined.
        """
        self._redo_stack.append(entry)

    def push_undo_for_redo(self, entry: dict) -> None:
        """
        Push an entry onto the undo stack without clearing redo.

        Called after performing a redo to maintain undo history.
        Unlike push(), this preserves the redo stack for continued
        redo operations.

        Args:
            entry: Dict containing undo data. Structure is caller-defined.
        """
        self._undo_stack.append(entry)

    # -------------------------------------------------------------------------
    # Pop operations - retrieving and removing entries
    # -------------------------------------------------------------------------

    def pop_undo(self) -> Optional[dict]:
        """
        Pop and return the most recent undo entry.

        Returns:
            The entry dict, or None if stack is empty.
        """
        if self._undo_stack:
            return self._undo_stack.pop()
        return None

    def pop_redo(self) -> Optional[dict]:
        """
        Pop and return the most recent redo entry.

        Returns:
            The entry dict, or None if stack is empty.
        """
        if self._redo_stack:
            return self._redo_stack.pop()
        return None

    # -------------------------------------------------------------------------
    # Clear operations - resetting stacks
    # -------------------------------------------------------------------------

    def clear(self) -> None:
        """Clear both undo and redo stacks. Use when loading new data."""
        self._undo_stack.clear()
        self._redo_stack.clear()

    def clear_redo(self) -> None:
        """Clear only the redo stack. Rarely needed directly - push() does this."""
        self._redo_stack.clear()
