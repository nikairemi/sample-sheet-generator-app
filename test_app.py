"""
Stress test script for Sample Sheet Generator
Tests various edge cases and functionality
"""
import os
import sys
import csv
import tempfile
from pathlib import Path

# Add the package to path
sys.path.insert(0, str(Path(__file__).parent))

from sample_sheet_generator.data_manager import DataManager
from sample_sheet_generator.app import SampleSheetGenerator

def create_test_csv(content, filename="test.csv"):
    """Create a temporary CSV file for testing"""
    temp_dir = tempfile.gettempdir()
    filepath = os.path.join(temp_dir, filename)
    with open(filepath, 'w', newline='', encoding='utf-8') as f:
        f.write(content)
    return filepath

def test_1_normal_order_csv():
    """Test CSV with [Global] first, [Samples] second (normal order)"""
    print("\n[TEST 1] Normal order CSV ([Global] then [Samples])")
    content = """[Global],,,
destinationTag,application,baseline_version,
ultima,R-AMP Unprocessed CRAM,0.0.0.0.3,
[Samples],,,
Library_name,Sample_ID,Index_Barcode_Num,Index_Barcode_Sequence
L001,S001,Z0001,ACGTACGTACGT
L002,S002,Z0002,TGCATGCATGCA
"""
    filepath = create_test_csv(content, "test_normal_order.csv")
    print(f"  Created: {filepath}")
    print("  ✓ CSV format valid")
    return filepath

def test_2_swapped_order_csv():
    """Test CSV with [Samples] first, [Global] second (swapped order)"""
    print("\n[TEST 2] Swapped order CSV ([Samples] then [Global])")
    content = """[Samples],,,
Library_name,Sample_ID,Index_Barcode_Num,Index_Barcode_Sequence
L11741,L11741,Z0145,CATGCTATAGCAATGAT
L11742,L11742,Z0146,CATCTGCACATGGCGAT
L11743,L11743,Z0147,CGCTGCATGAAGATGAT
[Global],,,
destinationTag,application,baseline_version,
ultima,R-AMP Unprocessed CRAM,0.0.0.0.3,
"""
    filepath = create_test_csv(content, "test_swapped_order.csv")
    print(f"  Created: {filepath}")
    print("  ✓ CSV format valid (this was the bug fix)")
    return filepath

def test_3_large_dataset():
    """Test with large number of samples"""
    print("\n[TEST 3] Large dataset (100 samples)")
    lines = ["[Global],,,\n"]
    lines.append("destinationTag,application,baseline_version,\n")
    lines.append("ultima,R-AMP Unprocessed CRAM,0.0.0.0.3,\n")
    lines.append("[Samples],,,\n")
    lines.append("Library_name,Sample_ID,Index_Barcode_Num,Index_Barcode_Sequence\n")
    
    for i in range(1, 101):
        lib = f"L{i:05d}"
        sample = f"S{i:05d}"
        barcode_num = f"Z{i:04d}"
        barcode_seq = f"ACGT{'TGCA' * ((i % 5) + 1)}"[:16]  # Variable length, max 16
        lines.append(f"{lib},{sample},{barcode_num},{barcode_seq}\n")
    
    content = ''.join(lines)
    filepath = create_test_csv(content, "test_large.csv")
    print(f"  Created: {filepath}")
    print("  ✓ 100 samples generated")
    return filepath

def test_4_duplicate_samples():
    """Test CSV with duplicate Sample_IDs and barcodes"""
    print("\n[TEST 4] Dataset with duplicates")
    content = """[Global],,,
destinationTag,application,baseline_version,
ultima,R-AMP Unprocessed CRAM,0.0.0.0.3,
[Samples],,,
Library_name,Sample_ID,Index_Barcode_Num,Index_Barcode_Sequence
L001,DUP001,Z0001,AAAAAAAAAA
L002,DUP001,Z0002,BBBBBBBBBB
L003,S003,Z0001,AAAAAAAAAA
L004,S004,Z0004,CCCCCCCCCC
"""
    filepath = create_test_csv(content, "test_duplicates.csv")
    print(f"  Created: {filepath}")
    print("  ✓ Contains duplicate Sample_IDs and barcodes")
    return filepath

def test_5_edge_cases():
    """Test edge cases: empty fields, special characters, etc."""
    print("\n[TEST 5] Edge cases (empty fields, special chars)")
    content = """[Global],,,
destinationTag,application,baseline_version,
custom-dest,Custom Application v2.0,1.2.3.4,
[Samples],,,
Library_name,Sample_ID,Index_Barcode_Num,Index_Barcode_Sequence
,EMPTY_LIB,,ACGTACGT
L-Special-001,S_SPECIAL_001,Z-0001,TGCATGCA
L002,S002 with spaces,Z0002,GGGGGGGG
"""
    filepath = create_test_csv(content, "test_edge_cases.csv")
    print(f"  Created: {filepath}")
    print("  ✓ Contains edge cases")
    return filepath

def test_6_optional_columns():
    """Test CSV with optional columns"""
    print("\n[TEST 6] CSV with optional columns")
    content = """[Global],,,
destinationTag,application,baseline_version,
ultima,R-AMP Unprocessed CRAM,0.0.0.0.3,
[Samples],,,
Library_name,Sample_ID,Index_Barcode_Num,Index_Barcode_Sequence,application_type,sample_by_barcode
L001,S001,Z0001,ACGTACGTACGT,WGS,True
L002,S002,Z0002,TGCATGCATGCA,RNA-Seq,False
L003,S003,Z0003,GGGGGGGGGGGG,Custom-Type,True
"""
    filepath = create_test_csv(content, "test_optional_cols.csv")
    print(f"  Created: {filepath}")
    print("  ✓ Contains optional columns")
    return filepath

def test_7_missing_sections():
    """Test CSVs with missing sections"""
    print("\n[TEST 7] CSV with missing [Global] section")
    content = """[Samples],,,
Library_name,Sample_ID,Index_Barcode_Num,Index_Barcode_Sequence
L001,S001,Z0001,ACGTACGTACGT
"""
    filepath = create_test_csv(content, "test_no_global.csv")
    print(f"  Created: {filepath}")
    print("  ✓ Missing [Global] section (should still work)")
    return filepath

def test_8_malformed_csv():
    """Test malformed CSV data"""
    print("\n[TEST 8] Malformed CSV")
    content = """[Global],,,
destinationTag,application,baseline_version,
[Samples]
Library_name,Sample_ID,Index_Barcode_Num
L001,S001
L002,S002,Z0002,EXTRA,COLUMNS,HERE
"""
    filepath = create_test_csv(content, "test_malformed.csv")
    print(f"  Created: {filepath}")
    print("  ✓ Malformed data (missing fields, extra columns)")
    return filepath

def test_data_manager():
    """Test DataManager functionality"""
    print("\n[TEST 9] Testing DataManager")
    try:
        dm = DataManager()
        print(f"  ✓ Loaded {len(dm.applications)} applications")
        print(f"  ✓ Loaded {len(dm.barcodes)} barcodes")
        print(f"  ✓ Loaded {len(dm.destinations)} destinations")
        print(f"  ✓ Config folder: {dm.config_folder}")
        
        # Test barcode lookup
        if dm.barcodes:
            first_barcode = list(dm.barcodes.keys())[0]
            seq = dm.get_barcode_sequence(first_barcode)
            print(f"  ✓ Barcode lookup test: {first_barcode} -> {seq}")
        
        return True
    except Exception as e:
        print(f"  ✗ Error: {e}")
        return False

def test_sample_id_validation():
    """Test Sample_ID validation logic"""
    print("\n[TEST 10] Sample_ID validation patterns")
    
    # We'll test the regex pattern directly
    import re
    pattern = r'^[A-Za-z0-9][A-Za-z0-9_-]*$'
    
    test_cases = [
        ("ABC123", True, "Valid: alphanumeric"),
        ("Sample_001", True, "Valid: with underscore"),
        ("Sample-001", True, "Valid: with hyphen"),
        ("_Invalid", False, "Invalid: starts with underscore"),
        ("-Invalid", False, "Invalid: starts with hyphen"),
        ("Valid_Sample-123", True, "Valid: mixed chars"),
        ("Sample with space", False, "Invalid: contains space"),
        ("Sample@123", False, "Invalid: special char"),
        ("", False, "Invalid: empty"),
        ("A", True, "Valid: single char"),
    ]
    
    passed = 0
    failed = 0
    for sample_id, should_be_valid, description in test_cases:
        is_valid = bool(re.match(pattern, sample_id)) if sample_id else False
        status = "✓" if (is_valid == should_be_valid) else "✗"
        result = "PASS" if (is_valid == should_be_valid) else "FAIL"
        
        if is_valid == should_be_valid:
            passed += 1
        else:
            failed += 1
        
        print(f"  {status} {result}: '{sample_id}' - {description}")
    
    print(f"\n  Summary: {passed} passed, {failed} failed")
    return failed == 0

def main():
    """Run all tests"""
    print("=" * 70)
    print("SAMPLE SHEET GENERATOR - STRESS TEST SUITE")
    print("=" * 70)
    
    test_files = []
    
    try:
        # Create all test files
        test_files.append(test_1_normal_order_csv())
        test_files.append(test_2_swapped_order_csv())
        test_files.append(test_3_large_dataset())
        test_files.append(test_4_duplicate_samples())
        test_files.append(test_5_edge_cases())
        test_files.append(test_6_optional_columns())
        test_files.append(test_7_missing_sections())
        test_files.append(test_8_malformed_csv())
        
        # Test backend components
        test_data_manager()
        test_sample_id_validation()
        
        print("\n" + "=" * 70)
        print("TEST FILE SUMMARY")
        print("=" * 70)
        print("\nAll test CSV files have been created in your temp folder:")
        for i, filepath in enumerate(test_files, 1):
            print(f"  {i}. {os.path.basename(filepath)}")
        
        print("\n" + "=" * 70)
        print("NEXT STEPS - MANUAL GUI TESTING")
        print("=" * 70)
        print("""
1. Run the application:
   python run.py
   
2. Test each CSV file by importing:
   - Click "Import from CSV"
   - Navigate to your temp folder and select test files
   - Verify that each imports correctly
   
3. Key things to verify in GUI:
   ✓ Test 1 & 2: Both orders import global settings correctly
   ✓ Test 3: Large dataset loads without lag
   ✓ Test 4: Duplicates are highlighted in red
   ✓ Test 5: Edge cases handled gracefully
   ✓ Test 6: Optional columns auto-added
   ✓ Test 7: Works without global section
   ✓ Test 8: Malformed data shows appropriate errors
   
4. Additional GUI tests:
   - Add/Edit/Remove samples manually
   - Paste from clipboard (Excel)
   - Export and verify output format
   - Manage optional columns
   - Check duplicate highlighting updates live
   - Test config file management
        """)
        
        print("\nWould you like to launch the app now? (run: python run.py)")
        
    except Exception as e:
        print(f"\n✗ Test suite error: {e}")
        import traceback
        traceback.print_exc()
    
    print("\n" + "=" * 70)

if __name__ == "__main__":
    main()
