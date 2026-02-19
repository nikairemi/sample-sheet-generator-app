#!/usr/bin/env python3
"""
Test that get_active_barcodes() returns correct barcodes based on mode
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from sample_sheet_generator.data_manager import DataManager

def test_active_barcodes():
    print("Testing get_active_barcodes() method")
    print("=" * 60)
    
    dm = DataManager()
    
    # Test default mode (Z barcodes)
    print("\n1. Default mode (internal_mode=False)")
    print(f"   internal_mode: {dm.internal_mode}")
    active = dm.get_active_barcodes()
    sample_keys = sorted(active.keys())[:5]
    print(f"   Sample barcodes: {sample_keys}")
    assert 'Z0008' in active, "Z0008 should be in active barcodes"
    assert 'UG-1' not in active, "UG-1 should not be in active barcodes"
    print("   ✓ Returns Z barcodes")
    
    # Test internal mode
    print("\n2. Internal mode (internal_mode=True)")
    dm.internal_mode = True
    print(f"   internal_mode: {dm.internal_mode}")
    active = dm.get_active_barcodes()
    sample_keys = sorted(active.keys())[:5]
    print(f"   Sample barcodes: {sample_keys}")
    assert 'UG-1' in active, "UG-1 should be in active barcodes"
    assert 'Z0008' not in active, "Z0008 should not be in active barcodes"
    print("   ✓ Returns UG barcodes")
    
    # Test switching back
    print("\n3. Switch back to Z mode")
    dm.internal_mode = False
    active = dm.get_active_barcodes()
    sample_keys = sorted(active.keys())[:5]
    print(f"   Sample barcodes: {sample_keys}")
    assert 'Z0008' in active, "Z0008 should be in active barcodes"
    print("   ✓ Returns Z barcodes again")
    
    print("\n" + "=" * 60)
    print("All tests PASSED! ✓")
    print("\nThe dropdowns will now show the correct barcodes based on mode.")

if __name__ == "__main__":
    test_active_barcodes()
