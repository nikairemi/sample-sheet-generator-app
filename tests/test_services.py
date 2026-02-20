"""
Services Tests
==============
Tests for service layer modules:
- sample_service: Sample validation, duplicate detection, sample building
- io_service: CSV parsing, clipboard handling
- undo_service: Undo/redo stack operations
- barcode_loader: Barcode CSV loading
- application_loader: Application CSV loading

Author: Nika Iremadze
Date: February 2026
"""

import unittest
from sample_sheet_generator.services import sample_service, io_service
from sample_sheet_generator.services.undo_service import UndoRedoStack
from sample_sheet_generator.constants import CHECK_OFF


# =============================================================================
# SAMPLE SERVICE TESTS
# =============================================================================

class TestSampleService(unittest.TestCase):
    def test_validate_sample_id_valid(self):
        self.assertTrue(sample_service.validate_sample_id('Sample_123'))
        self.assertTrue(sample_service.validate_sample_id('A-B_C'))

    def test_validate_sample_id_invalid(self):
        self.assertFalse(sample_service.validate_sample_id('Sample!'))
        self.assertFalse(sample_service.validate_sample_id('123@'))

    def test_find_duplicates(self):
        samples = [
            {"Sample_ID": "A"},
            {"Sample_ID": "B"},
            {"Sample_ID": "A"},
        ]
        dups = sample_service.find_duplicates(samples)
        self.assertEqual(dups['sample_id_duplicates'], ['A'])
        self.assertEqual(dups['barcode_duplicates'], [])

    def test_build_sample_data(self):
        sid, lib, bc_num, bc_seq = "S1", "Lib", "BC1", "SEQ1"
        sample, tree_vals = sample_service.build_sample_data(sid, lib, bc_num, bc_seq)
        self.assertEqual(sample["Sample_ID"], sid)
        self.assertEqual(tree_vals[0], CHECK_OFF)
        self.assertEqual(tree_vals[1], sid)


# =============================================================================
# IO SERVICE TESTS
# =============================================================================

class TestIOService(unittest.TestCase):
    def test_parse_clipboard(self):
        text = "Sample_ID\tLibrary_name\tIndex_Barcode_Num\tIndex_Barcode_Sequence\nA\tLib1\tBC1\tSEQ1"
        barcodes = {"BC1": "SEQ1"}
        optional_columns = []
        application_types = {}
        current_app = "WGS Native"
        added, skipped = io_service.parse_clipboard(
            text,
            barcodes=barcodes,
            optional_columns=optional_columns,
            application_types=application_types,
            current_app=current_app,
        )
        self.assertEqual(len(added), 2)
        self.assertEqual(added[1]["Sample_ID"], "A")


# =============================================================================
# UNDO SERVICE TESTS
# =============================================================================

class TestUndoRedoStack(unittest.TestCase):
    """Tests for UndoRedoStack service."""

    def test_initial_state(self):
        """Test initial state of undo/redo stack."""
        stack = UndoRedoStack()
        
        self.assertFalse(stack.can_undo)
        self.assertFalse(stack.can_redo)

    def test_push_enables_undo(self):
        """Test pushing state enables undo."""
        stack = UndoRedoStack()
        stack.push({'value': 1})
        
        self.assertTrue(stack.can_undo)
        self.assertFalse(stack.can_redo)

    def test_pop_undo_returns_state(self):
        """Test popping undo returns the pushed state."""
        stack = UndoRedoStack()
        stack.push({'value': 1})
        stack.push({'value': 2})
        
        state = stack.pop_undo()
        
        self.assertEqual(state, {'value': 2})

    def test_push_redo_enables_redo(self):
        """Test that push_redo enables redo."""
        stack = UndoRedoStack()
        stack.push({'value': 1})
        
        entry = stack.pop_undo()
        stack.push_redo(entry)  # Caller pushes to redo after undoing
        
        self.assertFalse(stack.can_undo)
        self.assertTrue(stack.can_redo)

    def test_pop_redo_returns_state(self):
        """Test popping redo returns the undone state."""
        stack = UndoRedoStack()
        stack.push({'value': 1})
        
        entry = stack.pop_undo()
        stack.push_redo(entry)  # Add to redo stack
        
        state = stack.pop_redo()
        
        self.assertEqual(state, {'value': 1})

    def test_push_undo_for_redo_enables_undo(self):
        """Test that push_undo_for_redo maintains undo after redo."""
        stack = UndoRedoStack()
        stack.push({'value': 1})
        
        entry = stack.pop_undo()
        stack.push_redo(entry)
        
        redo_entry = stack.pop_redo()
        stack.push_undo_for_redo(redo_entry)  # Re-add to undo
        
        self.assertTrue(stack.can_undo)

    def test_clear_empties_both_stacks(self):
        """Test clear removes all states."""
        stack = UndoRedoStack()
        stack.push({'value': 1})
        stack.push({'value': 2})
        stack.pop_undo()
        stack.push_redo({'value': 2})
        
        stack.clear()
        
        self.assertFalse(stack.can_undo)
        self.assertFalse(stack.can_redo)

    def test_maxlen_limits_stack_size(self):
        """Test maxlen limits the undo stack size."""
        stack = UndoRedoStack(max_depth=3)
        
        stack.push({'value': 1})
        stack.push({'value': 2})
        stack.push({'value': 3})
        stack.push({'value': 4})  # Should push out value 1
        
        # Should only have 3 states
        self.assertEqual(stack.undo_count, 3)

    def test_push_clears_redo(self):
        """Test that push() clears the redo stack."""
        stack = UndoRedoStack()
        stack.push({'value': 1})
        entry = stack.pop_undo()
        stack.push_redo(entry)  # Redo is now available
        
        self.assertTrue(stack.can_redo)
        
        stack.push({'value': 2})  # New action
        
        self.assertFalse(stack.can_redo)  # Redo should be cleared

    def test_pop_empty_undo_returns_none(self):
        """Test popping empty undo stack returns None."""
        stack = UndoRedoStack()
        
        state = stack.pop_undo()
        
        self.assertIsNone(state)

    def test_pop_empty_redo_returns_none(self):
        """Test popping empty redo stack returns None."""
        stack = UndoRedoStack()
        
        state = stack.pop_redo()
        
        self.assertIsNone(state)


if __name__ == "__main__":
    unittest.main()

