#!/usr/bin/env python3
"""
Test script to verify numeric barcode conversion in paste/import
"""

from sample_sheet_generator.services.io_service import parse_clipboard
from sample_sheet_generator.data_manager import DataManager
from sample_sheet_generator.constants import COL_SAMPLE_ID, COL_LIBRARY_NAME, COL_BARCODE_NUM, COL_BARCODE_SEQ

# Create data manager with real barcode data
dm = DataManager()

# Test clipboard text with numeric barcodes
clipboard_text = """Sample1\tLib1\t121
Sample2\tLib2\t122
Sample3\tLib3\tZ0001
Sample4\tLib4\tUG-123"""

print("Testing parse_clipboard with numeric barcodes:")
print("=" * 60)
print("Input clipboard text:")
print(clipboard_text)
print()

# Parse the clipboard
added, skipped = parse_clipboard(
    clipboard_text,
    barcodes=dm.barcodes,
    barcodes_internal=dm.barcodes_internal,
    optional_columns=[],
    application_types={},
    current_app=''
)

print(f"Added {len(added)} samples, skipped {skipped}")
print()

# Show results
for i, sample in enumerate(added, 1):
    print(f"Sample {i}:")
    print(f"  Sample_ID:            {sample[COL_SAMPLE_ID]}")
    print(f"  Library_name:         {sample[COL_LIBRARY_NAME]}")
    print(f"  Index_Barcode_Num:    {sample[COL_BARCODE_NUM]}")
    print(f"  Index_Barcode_Seq:    {sample[COL_BARCODE_SEQ][:20]}..." if len(sample[COL_BARCODE_SEQ]) > 20 else f"  Index_Barcode_Seq:    {sample[COL_BARCODE_SEQ]}")
    print()

print("Expected conversions:")
print("  121   -> UG-121 (with sequence auto-filled)")
print("  122   -> UG-122 (with sequence auto-filled)")
print("  Z0001 -> Z0001  (unchanged)")
print("  UG-123 -> UG-123 (unchanged)")
print()

# Verify conversions
success = True
if added[0][COL_BARCODE_NUM] != "UG-121":
    print(f"❌ Failed: Expected UG-121, got {added[0][COL_BARCODE_NUM]}")
    success = False
if added[1][COL_BARCODE_NUM] != "UG-122":
    print(f"❌ Failed: Expected UG-122, got {added[1][COL_BARCODE_NUM]}")
    success = False
if added[2][COL_BARCODE_NUM] != "Z0001":
    print(f"❌ Failed: Expected Z0001, got {added[2][COL_BARCODE_NUM]}")
    success = False
if added[3][COL_BARCODE_NUM] != "UG-123":
    print(f"❌ Failed: Expected UG-123, got {added[3][COL_BARCODE_NUM]}")
    success = False

# Check if sequences were auto-filled for internal barcodes
if added[0][COL_BARCODE_SEQ] and added[1][COL_BARCODE_SEQ]:
    print("✓ Sequences auto-filled for numeric barcodes converted to UG-###")
else:
    print("⚠ Sequences not auto-filled (might not exist in internal barcodes)")

if success:
    print("\n✓ All numeric barcode conversions working correctly!")
else:
    print("\n❌ Some conversions failed")
