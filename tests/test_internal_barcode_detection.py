#!/usr/bin/env python3
"""
Test script to verify internal barcode detection logic
"""

from sample_sheet_generator.constants import COL_SAMPLE_ID, COL_LIBRARY_NAME, COL_BARCODE_NUM, COL_BARCODE_SEQ
from sample_sheet_generator.data_manager import DataManager

# Create a mock data manager with test data
dm = DataManager()

# Mock some sample data
samples_with_internal = [
    {COL_SAMPLE_ID: 'Sample1', COL_LIBRARY_NAME: 'Lib1', COL_BARCODE_NUM: 'UG-001', COL_BARCODE_SEQ: 'ATCG'},
    {COL_SAMPLE_ID: 'Sample2', COL_LIBRARY_NAME: 'Lib2', COL_BARCODE_NUM: 'Z0001', COL_BARCODE_SEQ: 'GCTA'},
    {COL_SAMPLE_ID: 'Sample3', COL_LIBRARY_NAME: 'Lib3', COL_BARCODE_NUM: 'UG-002', COL_BARCODE_SEQ: 'TTGG'},
]

samples_with_z_only = [
    {COL_SAMPLE_ID: 'Sample1', COL_LIBRARY_NAME: 'Lib1', COL_BARCODE_NUM: 'Z0001', COL_BARCODE_SEQ: 'ATCG'},
    {COL_SAMPLE_ID: 'Sample2', COL_LIBRARY_NAME: 'Lib2', COL_BARCODE_NUM: 'Z0002', COL_BARCODE_SEQ: 'GCTA'},
]

# Test detection function
def has_internal_barcodes(samples):
    """Check if any samples contain internal barcodes (UG-### format)."""
    for sample in samples:
        barcode_num = sample.get(COL_BARCODE_NUM, '')
        if barcode_num.startswith('UG-'):
            return True
    return False

# Run tests
print("Test 1: Samples with internal barcodes")
print(f"  Input: {[s[COL_BARCODE_NUM] for s in samples_with_internal]}")
print(f"  Has internal barcodes: {has_internal_barcodes(samples_with_internal)}")
print(f"  Expected: True")
print()

print("Test 2: Samples with Z barcodes only")
print(f"  Input: {[s[COL_BARCODE_NUM] for s in samples_with_z_only]}")
print(f"  Has internal barcodes: {has_internal_barcodes(samples_with_z_only)}")
print(f"  Expected: False")
print()

# Test conversion function
def convert_internal_to_z(samples, ug_to_z, barcodes):
    """Convert internal barcodes (UG-###) to Z#### format."""
    converted = 0
    unconvertible = 0
    
    for sample in samples:
        barcode_num = sample.get(COL_BARCODE_NUM, '')
        if barcode_num.startswith('UG-'):
            z_barcode = ug_to_z.get(barcode_num)
            if z_barcode:
                sample[COL_BARCODE_NUM] = z_barcode
                sample[COL_BARCODE_SEQ] = barcodes.get(z_barcode, '')
                converted += 1
            else:
                unconvertible += 1
    
    return converted, unconvertible

if dm.internal_barcodes_available and dm.ug_to_z:
    print("Test 3: Conversion test (using real mappings)")
    test_samples = [
        {COL_SAMPLE_ID: 'Sample1', COL_LIBRARY_NAME: 'Lib1', COL_BARCODE_NUM: 'UG-001', COL_BARCODE_SEQ: 'ATCG'},
        {COL_SAMPLE_ID: 'Sample2', COL_LIBRARY_NAME: 'Lib2', COL_BARCODE_NUM: 'Z0001', COL_BARCODE_SEQ: 'GCTA'},
    ]
    
    # Get a real UG barcode from the mapping
    if dm.ug_to_z:
        real_ug = list(dm.ug_to_z.keys())[0]
        expected_z = dm.ug_to_z[real_ug]
        test_samples[0][COL_BARCODE_NUM] = real_ug
        
        print(f"  Before conversion: {test_samples[0][COL_BARCODE_NUM]}")
        converted, unconvertible = convert_internal_to_z(test_samples, dm.ug_to_z, dm.barcodes)
        print(f"  After conversion: {test_samples[0][COL_BARCODE_NUM]}")
        print(f"  Expected: {expected_z}")
        print(f"  Converted: {converted}, Unconvertible: {unconvertible}")
else:
    print("Test 3: Skipped (internal barcodes not available)")

print("\n✓ All detection logic tests completed")
