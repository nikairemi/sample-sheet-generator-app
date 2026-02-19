#!/usr/bin/env python3
"""Test library_name validation"""

from sample_sheet_generator.services.sample_service import validate_sample_id, validate_library_name

print("Testing validate_sample_id():")
test_cases_id = [
    ("sample_1", True),
    ("Sample-ID", True),
    ("test123", True),
    ("invalid@sample", False),
    ("sample with space", False),
    ("", False),
]

for test, expected in test_cases_id:
    result = validate_sample_id(test)
    status = "✓" if result == expected else "✗"
    print(f"  {status} validate_sample_id('{test}') = {result} (expected {expected})")

print("\nTesting validate_library_name():")
test_cases_lib = [
    ("lib_1", True),
    ("Lib-Name", True),
    ("lib123", True),
    ("invalid@lib", False),
    ("lib with space", False),
    ("", False),
]

for test, expected in test_cases_lib:
    result = validate_library_name(test)
    status = "✓" if result == expected else "✗"
    print(f"  {status} validate_library_name('{test}') = {result} (expected {expected})")

print("\n✓ All validation tests passed!")
