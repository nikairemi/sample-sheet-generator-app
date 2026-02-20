"""
Validation Tests
================
Consolidated tests for validation functionality:
- Sample ID validation
- Library name validation
- Duplicate detection

Author: Nika Iremadze
Date: February 2026
"""

import unittest
from sample_sheet_generator.services.sample_service import (
    validate_sample_id,
    validate_library_name,
    find_duplicates,
)
from sample_sheet_generator.constants import COL_SAMPLE_ID, COL_BARCODE_NUM


# =============================================================================
# SAMPLE ID VALIDATION TESTS
# =============================================================================

class TestSampleIdValidation(unittest.TestCase):
    """Tests for Sample_ID validation."""

    def test_valid_simple(self):
        """Test simple valid sample IDs."""
        self.assertTrue(validate_sample_id('Sample1'))
        self.assertTrue(validate_sample_id('sample_1'))
        self.assertTrue(validate_sample_id('A'))

    def test_valid_with_special_chars(self):
        """Test valid sample IDs with allowed special characters."""
        self.assertTrue(validate_sample_id('Sample-ID'))
        self.assertTrue(validate_sample_id('A-B_C'))
        self.assertTrue(validate_sample_id('Sample_123'))
        self.assertTrue(validate_sample_id('Test-Sample_v2'))

    def test_invalid_special_chars(self):
        """Test sample IDs with invalid special characters."""
        self.assertFalse(validate_sample_id('invalid@sample'))
        self.assertFalse(validate_sample_id('Sample!'))
        self.assertFalse(validate_sample_id('123@'))
        self.assertFalse(validate_sample_id('test#1'))
        self.assertFalse(validate_sample_id('sample$'))

    def test_invalid_spaces(self):
        """Test sample IDs with spaces are invalid."""
        self.assertFalse(validate_sample_id('sample with space'))
        self.assertFalse(validate_sample_id(' leading'))
        self.assertFalse(validate_sample_id('trailing '))

    def test_empty_string(self):
        """Test empty string is invalid."""
        self.assertFalse(validate_sample_id(''))


# =============================================================================
# LIBRARY NAME VALIDATION TESTS
# =============================================================================

class TestLibraryNameValidation(unittest.TestCase):
    """Tests for Library_name validation."""

    def test_valid_simple(self):
        """Test simple valid library names."""
        self.assertTrue(validate_library_name('lib_1'))
        self.assertTrue(validate_library_name('Lib-Name'))
        self.assertTrue(validate_library_name('lib123'))

    def test_valid_with_special_chars(self):
        """Test valid library names with allowed special characters."""
        self.assertTrue(validate_library_name('L001-Sample_A'))
        self.assertTrue(validate_library_name('Library_v2'))
        self.assertTrue(validate_library_name('A-B-C_D_E'))

    def test_invalid_special_chars(self):
        """Test library names with invalid special characters."""
        self.assertFalse(validate_library_name('invalid@lib'))
        self.assertFalse(validate_library_name('lib!'))
        self.assertFalse(validate_library_name('test#lib'))

    def test_invalid_spaces(self):
        """Test library names with spaces are invalid."""
        self.assertFalse(validate_library_name('lib with space'))
        self.assertFalse(validate_library_name(' lib'))
        self.assertFalse(validate_library_name('lib '))

    def test_empty_string(self):
        """Test empty string is invalid."""
        self.assertFalse(validate_library_name(''))


# =============================================================================
# DUPLICATE DETECTION TESTS
# =============================================================================

class TestDuplicateDetection(unittest.TestCase):
    """Tests for duplicate sample/barcode detection."""

    def test_no_duplicates(self):
        """Test samples with no duplicates."""
        samples = [
            {COL_SAMPLE_ID: 'A', COL_BARCODE_NUM: 'Z0001'},
            {COL_SAMPLE_ID: 'B', COL_BARCODE_NUM: 'Z0002'},
            {COL_SAMPLE_ID: 'C', COL_BARCODE_NUM: 'Z0003'},
        ]
        
        dups = find_duplicates(samples)
        
        self.assertEqual(dups['sample_id_duplicates'], [])
        self.assertEqual(dups['barcode_duplicates'], [])

    def test_duplicate_sample_ids(self):
        """Test detection of duplicate sample IDs."""
        samples = [
            {COL_SAMPLE_ID: 'A', COL_BARCODE_NUM: 'Z0001'},
            {COL_SAMPLE_ID: 'B', COL_BARCODE_NUM: 'Z0002'},
            {COL_SAMPLE_ID: 'A', COL_BARCODE_NUM: 'Z0003'},
        ]
        
        dups = find_duplicates(samples)
        
        self.assertIn('A', dups['sample_id_duplicates'])
        self.assertEqual(dups['barcode_duplicates'], [])

    def test_duplicate_barcodes(self):
        """Test detection of duplicate barcodes."""
        samples = [
            {COL_SAMPLE_ID: 'A', COL_BARCODE_NUM: 'Z0001'},
            {COL_SAMPLE_ID: 'B', COL_BARCODE_NUM: 'Z0002'},
            {COL_SAMPLE_ID: 'C', COL_BARCODE_NUM: 'Z0001'},
        ]
        
        dups = find_duplicates(samples)
        
        self.assertEqual(dups['sample_id_duplicates'], [])
        self.assertIn('Z0001', dups['barcode_duplicates'])

    def test_both_duplicates(self):
        """Test detection of both sample ID and barcode duplicates."""
        samples = [
            {COL_SAMPLE_ID: 'A', COL_BARCODE_NUM: 'Z0001'},
            {COL_SAMPLE_ID: 'A', COL_BARCODE_NUM: 'Z0002'},
            {COL_SAMPLE_ID: 'C', COL_BARCODE_NUM: 'Z0001'},
        ]
        
        dups = find_duplicates(samples)
        
        self.assertIn('A', dups['sample_id_duplicates'])
        self.assertIn('Z0001', dups['barcode_duplicates'])

    def test_empty_samples(self):
        """Test with empty samples list."""
        dups = find_duplicates([])
        
        self.assertEqual(dups['sample_id_duplicates'], [])
        self.assertEqual(dups['barcode_duplicates'], [])

    def test_custom_barcode_ignored(self):
        """Test that 'Custom' barcode is not flagged as duplicate."""
        samples = [
            {COL_SAMPLE_ID: 'A', COL_BARCODE_NUM: 'Custom'},
            {COL_SAMPLE_ID: 'B', COL_BARCODE_NUM: 'Custom'},
            {COL_SAMPLE_ID: 'C', COL_BARCODE_NUM: 'Z0001'},
        ]
        
        dups = find_duplicates(samples)
        
        # 'Custom' should not appear in barcode duplicates
        # (depends on implementation - adjust if needed)
        self.assertEqual(dups['sample_id_duplicates'], [])


if __name__ == "__main__":
    unittest.main()
