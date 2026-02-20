"""
Barcode Tests
=============
Consolidated tests for barcode-related functionality:
- Barcode format detection (Z#### vs UG-###)
- Conversion between Z and UG formats
- Internal barcode mode behavior
- Numeric barcode conversion during paste/import

Author: Nika Iremadze
Date: February 2026
"""

import unittest
from sample_sheet_generator.constants import COL_SAMPLE_ID, COL_BARCODE_NUM, COL_BARCODE_SEQ
from sample_sheet_generator.data_manager import DataManager
from sample_sheet_generator.services.barcode_conversion_service import (
    convert_z_to_ug,
    convert_ug_to_z,
    detect_internal_barcodes,
    count_internal_barcodes,
)


# =============================================================================
# BARCODE CONVERSION SERVICE TESTS
# =============================================================================

class TestBarcodeConversionService(unittest.TestCase):
    """Tests for the barcode conversion functions."""

    def test_convert_z_to_ug_basic(self):
        """Test basic Z to UG conversion."""
        z_to_ug_map = {'Z0008': 'UG-1', 'Z0113': 'UG-2'}
        barcodes_internal = {'UG-1': 'ATCGATCG', 'UG-2': 'GCTAGCTA'}
        
        samples = [
            {COL_SAMPLE_ID: 'S1', COL_BARCODE_NUM: 'Z0008', COL_BARCODE_SEQ: ''},
        ]
        
        result = convert_z_to_ug(samples, z_to_ug_map, barcodes_internal)
        
        self.assertEqual(result[0][COL_BARCODE_NUM], 'UG-1')
        self.assertEqual(result[0][COL_BARCODE_SEQ], 'ATCGATCG')

    def test_convert_z_to_ug_not_in_map(self):
        """Test Z barcode not in mapping stays unchanged."""
        z_to_ug_map = {'Z0008': 'UG-1'}
        barcodes_internal = {'UG-1': 'ATCGATCG'}
        
        samples = [
            {COL_SAMPLE_ID: 'S1', COL_BARCODE_NUM: 'Z9999', COL_BARCODE_SEQ: 'ORIG'},
        ]
        
        result = convert_z_to_ug(samples, z_to_ug_map, barcodes_internal)
        
        # Should remain unchanged
        self.assertEqual(result[0][COL_BARCODE_NUM], 'Z9999')
        self.assertEqual(result[0][COL_BARCODE_SEQ], 'ORIG')

    def test_convert_z_to_ug_empty_samples(self):
        """Test empty samples list returns empty."""
        z_to_ug_map = {}
        barcodes_internal = {}
        
        result = convert_z_to_ug([], z_to_ug_map, barcodes_internal)
        
        self.assertEqual(result, [])

    def test_convert_ug_to_z_basic(self):
        """Test basic UG to Z conversion."""
        ug_to_z_map = {'UG-1': 'Z0008', 'UG-2': 'Z0113'}
        barcodes_external = {'Z0008': 'ATCGATCG', 'Z0113': 'GCTAGCTA'}
        
        samples = [
            {COL_SAMPLE_ID: 'S1', COL_BARCODE_NUM: 'UG-1', COL_BARCODE_SEQ: ''},
        ]
        
        result, unconvertible = convert_ug_to_z(samples, ug_to_z_map, barcodes_external)
        
        self.assertEqual(result[0][COL_BARCODE_NUM], 'Z0008')
        self.assertEqual(result[0][COL_BARCODE_SEQ], 'ATCGATCG')
        self.assertEqual(unconvertible, [])

    def test_convert_ug_to_z_not_in_map(self):
        """Test UG barcode not in mapping returns unconvertible."""
        ug_to_z_map = {'UG-1': 'Z0008'}
        barcodes_external = {'Z0008': 'ATCGATCG'}
        
        samples = [
            {COL_SAMPLE_ID: 'S1', COL_BARCODE_NUM: 'UG-999', COL_BARCODE_SEQ: 'ORIG'},
        ]
        
        result, unconvertible = convert_ug_to_z(samples, ug_to_z_map, barcodes_external)
        
        # Should remain unchanged and be listed as unconvertible
        self.assertEqual(result[0][COL_BARCODE_NUM], 'UG-999')
        self.assertIn('S1', unconvertible)


class TestBarcodeDetection(unittest.TestCase):
    """Tests for barcode format detection."""

    def test_detect_internal_barcodes_mixed(self):
        """Test detection with mixed barcode types."""
        samples = [
            {COL_BARCODE_NUM: 'UG-001'},
            {COL_BARCODE_NUM: 'Z0001'},
            {COL_BARCODE_NUM: 'UG-002'},
        ]
        
        self.assertTrue(detect_internal_barcodes(samples))

    def test_detect_internal_barcodes_z_only(self):
        """Test detection with Z barcodes only."""
        samples = [
            {COL_BARCODE_NUM: 'Z0001'},
            {COL_BARCODE_NUM: 'Z0002'},
        ]
        
        self.assertFalse(detect_internal_barcodes(samples))

    def test_detect_internal_barcodes_empty(self):
        """Test detection with empty samples list."""
        self.assertFalse(detect_internal_barcodes([]))

    def test_count_internal_barcodes(self):
        """Test counting internal barcodes."""
        samples = [
            {COL_BARCODE_NUM: 'UG-001'},
            {COL_BARCODE_NUM: 'Z0001'},
            {COL_BARCODE_NUM: 'UG-002'},
            {COL_BARCODE_NUM: 'UG-003'},
        ]
        
        self.assertEqual(count_internal_barcodes(samples), 3)


# =============================================================================
# DATA MANAGER BARCODE TESTS
# =============================================================================

class TestDataManagerBarcodes(unittest.TestCase):
    """Tests for DataManager barcode functionality."""

    def setUp(self):
        """Create DataManager for testing."""
        self.dm = DataManager()

    def test_internal_barcodes_available(self):
        """Verify internal barcodes are loaded if file exists."""
        # This depends on whether internalbarcodes.csv exists
        if self.dm.internal_barcodes_available:
            self.assertGreater(len(self.dm.barcodes_internal), 0)
            self.assertGreater(len(self.dm.z_to_ug), 0)
            self.assertGreater(len(self.dm.ug_to_z), 0)

    def test_get_active_barcodes_z_mode(self):
        """Test get_active_barcodes returns Z barcodes when mode is False."""
        self.dm.internal_mode = False
        active = self.dm.get_active_barcodes()
        
        # Should contain Z-format barcodes
        z_barcodes = [k for k in active.keys() if k.startswith('Z') or k == 'Custom']
        self.assertGreater(len(z_barcodes), 0)

    def test_get_active_barcodes_ug_mode(self):
        """Test get_active_barcodes returns UG barcodes when mode is True."""
        if not self.dm.internal_barcodes_available:
            self.skipTest("Internal barcodes not available")
        
        self.dm.internal_mode = True
        active = self.dm.get_active_barcodes()
        
        # Should contain UG-format barcodes
        ug_barcodes = [k for k in active.keys() if k.startswith('UG-')]
        self.assertGreater(len(ug_barcodes), 0)

    def test_mode_switching_preserves_data(self):
        """Test that mode switch back and forth preserves barcode data."""
        if not self.dm.internal_barcodes_available:
            self.skipTest("Internal barcodes not available")
        
        # Get counts in each mode
        self.dm.internal_mode = False
        z_count = len(self.dm.get_active_barcodes())
        
        self.dm.internal_mode = True
        ug_count = len(self.dm.get_active_barcodes())
        
        self.dm.internal_mode = False
        z_count_after = len(self.dm.get_active_barcodes())
        
        self.assertEqual(z_count, z_count_after)


# =============================================================================
# INTEGRATION TESTS
# =============================================================================

class TestBarcodeConversionIntegration(unittest.TestCase):
    """Integration tests for barcode conversion using real data."""

    def setUp(self):
        """Create DataManager for testing."""
        self.dm = DataManager()

    def test_z_to_ug_round_trip(self):
        """Test Z → UG → Z round-trip conversion."""
        if not self.dm.internal_barcodes_available or not self.dm.z_to_ug:
            self.skipTest("Internal barcodes or mappings not available")
        
        # Pick a Z barcode that has a mapping
        test_z = list(self.dm.z_to_ug.keys())[0]
        expected_ug = self.dm.z_to_ug[test_z]
        
        # Create sample with Z barcode
        samples = [
            {COL_SAMPLE_ID: 'S1', COL_BARCODE_NUM: test_z, COL_BARCODE_SEQ: ''},
        ]
        
        # Convert Z to UG
        result = convert_z_to_ug(samples, self.dm.z_to_ug, self.dm.barcodes_internal)
        self.assertEqual(result[0][COL_BARCODE_NUM], expected_ug)
        
        # Convert back to Z
        result, unconvertible = convert_ug_to_z(result, self.dm.ug_to_z, self.dm.barcodes)
        self.assertEqual(result[0][COL_BARCODE_NUM], test_z)
        self.assertEqual(unconvertible, [])

    def test_unconvertible_ug_barcode(self):
        """Test that UG barcodes without Z equivalent are tracked."""
        if not self.dm.internal_barcodes_available:
            self.skipTest("Internal barcodes not available")
        
        # Find a UG barcode that's NOT in ug_to_z (if any exist)
        unconvertible_ugs = [ug for ug in self.dm.barcodes_internal.keys() 
                            if ug not in self.dm.ug_to_z]
        
        if not unconvertible_ugs:
            self.skipTest("All UG barcodes have Z mappings")
        
        test_ug = unconvertible_ugs[0]
        samples = [
            {COL_SAMPLE_ID: 'TestSample', COL_BARCODE_NUM: test_ug, COL_BARCODE_SEQ: ''},
        ]
        
        result, unconvertible = convert_ug_to_z(samples, self.dm.ug_to_z, self.dm.barcodes)
        
        # Should be listed as unconvertible
        self.assertIn('TestSample', unconvertible)
        # Original barcode should remain
        self.assertEqual(result[0][COL_BARCODE_NUM], test_ug)


if __name__ == "__main__":
    unittest.main()
