"""
UI Tests
========
Consolidated tests for UI-related functionality:
- Dropdown consistency between internal/external mode
- Mode switching behavior
- Unconvertible sample handling during mode switch

Note: These tests test the data model behavior that drives UI.
Actual UI (tkinter) tests require a display and are done manually.

Author: Nika Iremadze
Date: February 2026
"""

import unittest
from sample_sheet_generator.data_manager import DataManager
from sample_sheet_generator.constants import COL_SAMPLE_ID, COL_BARCODE_NUM, COL_BARCODE_SEQ
from sample_sheet_generator.services.barcode_conversion_service import (
    convert_ug_to_z,
    detect_internal_barcodes,
)


# =============================================================================
# DROPDOWN BEHAVIOR TESTS
# =============================================================================

class TestDropdownConsistency(unittest.TestCase):
    """Tests for dropdown barcode selection consistency."""

    def setUp(self):
        """Create DataManager for testing."""
        self.dm = DataManager()

    def test_z_mode_excludes_internal_barcodes(self):
        """Test that Z mode returns external barcodes (not UG- prefixed)."""
        self.dm.internal_mode = False
        active = self.dm.get_active_barcodes()
        
        # Get non-Custom barcodes
        barcodes = [k for k in active.keys() if k != 'Custom']
        
        # None should start with UG- (internal barcode prefix)
        for bc in barcodes:
            self.assertFalse(bc.startswith('UG-'), f"External mode should not have UG barcodes, got {bc}")

    def test_ug_mode_barcodes_start_with_ug(self):
        """Test that UG mode returns barcodes starting with UG-."""
        if not self.dm.internal_barcodes_available:
            self.skipTest("Internal barcodes not available")
        
        self.dm.internal_mode = True
        active = self.dm.get_active_barcodes()
        
        # All should start with UG-
        for bc in active.keys():
            self.assertTrue(bc.startswith('UG-'), f"Expected UG barcode, got {bc}")

    def test_mode_switch_changes_active_barcodes(self):
        """Test that mode switch changes active barcodes."""
        if not self.dm.internal_barcodes_available:
            self.skipTest("Internal barcodes not available")
        
        self.dm.internal_mode = False
        z_barcodes = set(self.dm.get_active_barcodes().keys())
        
        self.dm.internal_mode = True
        ug_barcodes = set(self.dm.get_active_barcodes().keys())
        
        # Should be different barcode sets
        self.assertNotEqual(z_barcodes, ug_barcodes)


# =============================================================================
# MODE SWITCHING TESTS
# =============================================================================

class TestModeSwitching(unittest.TestCase):
    """Tests for internal/external mode switching behavior."""

    def setUp(self):
        """Create DataManager for testing."""
        self.dm = DataManager()

    def test_initial_mode_is_external(self):
        """Test that initial mode is external (Z barcodes)."""
        self.assertFalse(self.dm.internal_mode)

    def test_mode_can_be_toggled(self):
        """Test that mode can be toggled."""
        self.assertFalse(self.dm.internal_mode)
        
        self.dm.internal_mode = True
        self.assertTrue(self.dm.internal_mode)
        
        self.dm.internal_mode = False
        self.assertFalse(self.dm.internal_mode)

    def test_mode_toggle_independent_of_samples(self):
        """Test that mode flag changes regardless of sample content."""
        # The mode flag should change even if samples can't be converted
        # (conversion is a separate operation)
        
        self.dm.internal_mode = True
        self.assertTrue(self.dm.internal_mode)
        
        # Even without samples, mode should switch
        self.dm.internal_mode = False
        self.assertFalse(self.dm.internal_mode)


# =============================================================================
# UNCONVERTIBLE SAMPLE TESTS
# =============================================================================

class TestUnconvertibleSamples(unittest.TestCase):
    """Tests for handling samples that cannot be converted between modes."""

    def setUp(self):
        """Create DataManager for testing."""
        self.dm = DataManager()

    def test_detect_unconvertible_ug_samples(self):
        """Test detection of UG samples without Z equivalent."""
        if not self.dm.internal_barcodes_available:
            self.skipTest("Internal barcodes not available")
        
        # Find UG barcodes without Z mapping
        unconvertible_ugs = [ug for ug in self.dm.barcodes_internal.keys()
                            if ug not in self.dm.ug_to_z]
        
        # Test one if any exist
        if unconvertible_ugs:
            test_ug = unconvertible_ugs[0]
            samples = [
                {COL_SAMPLE_ID: 'Test', COL_BARCODE_NUM: test_ug, COL_BARCODE_SEQ: ''},
            ]
            _, failed = convert_ug_to_z(samples, self.dm.ug_to_z, self.dm.barcodes)
            self.assertIn('Test', failed)

    def test_convertible_vs_unconvertible_counting(self):
        """Test counting convertible vs unconvertible samples."""
        if not self.dm.internal_barcodes_available:
            self.skipTest("Internal barcodes not available")
        
        # Create test samples with mixed barcodes
        samples = []
        
        # Add some convertible UG barcodes
        convertible_ugs = [ug for ug in self.dm.barcodes_internal.keys()
                         if ug in self.dm.ug_to_z][:2]
        
        for i, ug in enumerate(convertible_ugs):
            samples.append({
                COL_SAMPLE_ID: f'Sample_c{i}',
                COL_BARCODE_NUM: ug,
                COL_BARCODE_SEQ: self.dm.barcodes_internal.get(ug, '')
            })
        
        # Add unconvertible UG barcode if any exist
        unconvertible_ugs = [ug for ug in self.dm.barcodes_internal.keys()
                           if ug not in self.dm.ug_to_z][:1]
        
        for i, ug in enumerate(unconvertible_ugs):
            samples.append({
                COL_SAMPLE_ID: f'Sample_u{i}',
                COL_BARCODE_NUM: ug,
                COL_BARCODE_SEQ: self.dm.barcodes_internal.get(ug, '')
            })
        
        # Try to convert all UG to Z
        _, failed = convert_ug_to_z(samples, self.dm.ug_to_z, self.dm.barcodes)
        
        self.assertEqual(len(failed), len(unconvertible_ugs))

    def test_unconvertible_samples_keep_ug_format(self):
        """Test that unconvertible samples keep their UG format."""
        if not self.dm.internal_barcodes_available:
            self.skipTest("Internal barcodes not available")
        
        # Find an unconvertible UG if any exist
        unconvertible_ugs = [ug for ug in self.dm.barcodes_internal.keys()
                            if ug not in self.dm.ug_to_z]
        
        if not unconvertible_ugs:
            self.skipTest("All UG barcodes have Z mappings")
        
        test_ug = unconvertible_ugs[0]
        sample = {
            COL_SAMPLE_ID: 'Test',
            COL_BARCODE_NUM: test_ug,
            COL_BARCODE_SEQ: self.dm.barcodes_internal.get(test_ug, '')
        }
        
        result, _ = convert_ug_to_z([sample], self.dm.ug_to_z, self.dm.barcodes)
        
        # Sample should keep original UG barcode
        self.assertEqual(result[0][COL_BARCODE_NUM], test_ug)
        self.assertTrue(result[0][COL_BARCODE_NUM].startswith('UG-'))


# =============================================================================
# INTERNAL BARCODE DETECTION TESTS
# =============================================================================

class TestInternalBarcodeDetection(unittest.TestCase):
    """Tests for detecting internal barcodes in sample data."""

    def test_detect_with_ug_barcodes(self):
        """Test detection when UG barcodes are present."""
        samples = [
            {COL_BARCODE_NUM: 'Z0001'},
            {COL_BARCODE_NUM: 'UG-001'},
            {COL_BARCODE_NUM: 'Z0002'},
        ]
        
        self.assertTrue(detect_internal_barcodes(samples))

    def test_detect_without_ug_barcodes(self):
        """Test detection when only Z barcodes are present."""
        samples = [
            {COL_BARCODE_NUM: 'Z0001'},
            {COL_BARCODE_NUM: 'Z0002'},
            {COL_BARCODE_NUM: 'Z0003'},
        ]
        
        self.assertFalse(detect_internal_barcodes(samples))

    def test_detect_all_ug_barcodes(self):
        """Test detection when all barcodes are UG."""
        samples = [
            {COL_BARCODE_NUM: 'UG-001'},
            {COL_BARCODE_NUM: 'UG-002'},
        ]
        
        self.assertTrue(detect_internal_barcodes(samples))

    def test_detect_empty_sample_list(self):
        """Test detection with empty sample list."""
        self.assertFalse(detect_internal_barcodes([]))

    def test_detect_empty_barcode(self):
        """Test detection handles empty barcode values."""
        samples = [
            {COL_BARCODE_NUM: ''},
            {COL_BARCODE_NUM: ''},
        ]
        
        self.assertFalse(detect_internal_barcodes(samples))


if __name__ == "__main__":
    unittest.main()
