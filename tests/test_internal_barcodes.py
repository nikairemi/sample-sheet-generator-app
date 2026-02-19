#!/usr/bin/env python3
"""
Test script for internal barcode mode feature
"""

import sys
import os

# Add the package to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from sample_sheet_generator.data_manager import DataManager
from sample_sheet_generator.constants import COL_BARCODE_NUM, COL_BARCODE_SEQ, COL_SAMPLE_ID

def test_internal_barcodes():
    """Test internal barcode loading and conversion logic."""
    print("=" * 60)
    print("Testing Internal Barcode Mode Feature")
    print("=" * 60)
    
    # Initialize DataManager
    dm = DataManager()
    
    # Test 1: Verify internal barcodes are loaded
    print("\n1. Internal Barcodes Loading")
    print(f"   Available: {dm.internal_barcodes_available}")
    print(f"   Total internal barcodes: {len(dm.barcodes_internal)}")
    print(f"   Barcodes with Z mappings: {len(dm.z_to_ug)}")
    assert dm.internal_barcodes_available, "Internal barcodes should be available"
    assert len(dm.barcodes_internal) > 0, "Should have internal barcodes"
    print("   ✓ PASSED")
    
    # Test 2: Test Z to UG conversion
    print("\n2. Z to UG Conversion")
    test_samples = [
        {COL_SAMPLE_ID: 'Sample1', COL_BARCODE_NUM: 'Z0008', COL_BARCODE_SEQ: ''},
        {COL_SAMPLE_ID: 'Sample2', COL_BARCODE_NUM: 'Z0113', COL_BARCODE_SEQ: ''},
    ]
    
    for sample in test_samples:
        z_barcode = sample[COL_BARCODE_NUM]
        if z_barcode in dm.z_to_ug:
            ug_id = dm.z_to_ug[z_barcode]
            sample[COL_BARCODE_NUM] = ug_id
            if ug_id in dm.barcodes_internal:
                sample[COL_BARCODE_SEQ] = dm.barcodes_internal[ug_id]
            print(f"   {z_barcode} → {ug_id}: {sample[COL_BARCODE_SEQ][:20]}...")
    
    assert test_samples[0][COL_BARCODE_NUM] == 'UG-1', "Z0008 should convert to UG-1"
    assert test_samples[1][COL_BARCODE_NUM] == 'UG-2', "Z0113 should convert to UG-2"
    print("   ✓ PASSED")
    
    # Test 3: Test UG to Z conversion (round-trip)
    print("\n3. UG to Z Conversion (Round-trip)")
    for sample in test_samples:
        ug_id = sample[COL_BARCODE_NUM]
        if ug_id.startswith('UG-') and ug_id in dm.ug_to_z:
            z_barcode = dm.ug_to_z[ug_id]
            sample[COL_BARCODE_NUM] = z_barcode
            if z_barcode in dm.barcodes:
                sample[COL_BARCODE_SEQ] = dm.barcodes[z_barcode]
            print(f"   {ug_id} → {z_barcode}: {sample[COL_BARCODE_SEQ][:20]}...")
    
    assert test_samples[0][COL_BARCODE_NUM] == 'Z0008', "UG-1 should convert back to Z0008"
    assert test_samples[1][COL_BARCODE_NUM] == 'Z0113', "UG-2 should convert back to Z0113"
    print("   ✓ PASSED")
    
    # Test 4: Test UG without Z mapping
    print("\n4. UG Barcode Without Z Mapping")
    unconvertible_sample = {
        COL_SAMPLE_ID: 'Sample3',
        COL_BARCODE_NUM: 'UG-7',
        COL_BARCODE_SEQ: dm.barcodes_internal.get('UG-7', '')
    }
    
    original_ug = unconvertible_sample[COL_BARCODE_NUM]
    unconvertible_samples = []
    
    if original_ug.startswith('UG-'):
        if original_ug in dm.ug_to_z:
            z_barcode = dm.ug_to_z[original_ug]
            unconvertible_sample[COL_BARCODE_NUM] = z_barcode
        else:
            # Cannot convert - should stay as UG
            unconvertible_samples.append(unconvertible_sample[COL_SAMPLE_ID])
            print(f"   {original_ug} has no Z mapping (kept as-is)")
    
    assert unconvertible_sample[COL_BARCODE_NUM] == 'UG-7', "UG-7 should remain UG-7"
    assert len(unconvertible_samples) == 1, "Should detect one unconvertible sample"
    print(f"   Unconvertible samples: {unconvertible_samples}")
    print("   ✓ PASSED")
    
    # Test 5: Verify sequence lookups work for both barcode types
    print("\n5. Sequence Lookup for Both Barcode Types")
    test_lookups = [
        ('Z0008', dm.barcodes),
        ('UG-1', dm.barcodes_internal),
    ]
    
    for barcode, lookup_dict in test_lookups:
        if barcode in lookup_dict:
            seq = lookup_dict[barcode]
            print(f"   {barcode}: {seq[:20]}... ✓")
        else:
            print(f"   {barcode}: NOT FOUND ✗")
            assert False, f"{barcode} should be found"
    
    print("   ✓ PASSED")
    
    # Test 6: Verify get_active_barcodes() returns correct barcodes based on mode
    print("\n6. get_active_barcodes() Mode Switching")
    
    # Default mode
    dm.internal_mode = False
    active = dm.get_active_barcodes()
    assert 'Z0008' in active, "Z0008 should be in active barcodes when internal_mode=False"
    assert 'UG-1' not in active, "UG-1 should not be in active barcodes when internal_mode=False"
    print("   internal_mode=False: Returns Z barcodes ✓")
    
    # Internal mode
    dm.internal_mode = True
    active = dm.get_active_barcodes()
    assert 'UG-1' in active, "UG-1 should be in active barcodes when internal_mode=True"
    assert 'Z0008' not in active, "Z0008 should not be in active barcodes when internal_mode=True"
    print("   internal_mode=True: Returns UG barcodes ✓")
    
    print("   ✓ PASSED")
    
    print("\n" + "=" * 60)
    print("All tests PASSED! ✓")
    print("=" * 60)
    print("\nFeature is ready for manual testing:")
    print("1. Launch the app: python3 run.py")
    print("2. Look for 'Internal Barcode Mode' in the Edit menu")
    print("3. Add samples with Z barcodes")
    print("4. Toggle 'Internal Barcode Mode' to see UG IDs")
    print("5. Verify input dropdown shows UG-### options")
    print("6. Double-click a barcode cell - inline dropdown should show UG IDs")
    print("7. Toggle back off - dropdowns should return to Z#### barcodes")
    print("8. Verify conversion warnings for samples without Z equivalents")
    print("9. Export and verify UG IDs appear in output when in internal mode")
    print("10. Restart app to verify state persistence")

if __name__ == "__main__":
    test_internal_barcodes()
