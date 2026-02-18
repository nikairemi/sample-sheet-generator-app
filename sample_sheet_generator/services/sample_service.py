"""
Sample Service
==============
Pure business logic for sample validation, data construction, and
duplicate detection.  No tkinter dependencies.
"""

import re


def validate_sample_id(sample_id):
    """
    Validate a Sample_ID string.

    Rules: only letters, numbers, hyphens (``-``), and underscores (``_``).

    Args:
        sample_id: The string to validate.

    Returns:
        ``True`` if valid, ``False`` otherwise.
    """
    if not sample_id:
        return False
    return bool(re.match(r'^[a-zA-Z0-9_-]+$', sample_id))


def build_sample_data(sample_id, library_name, barcode_num, barcode_seq,
                      optional_columns=None, optional_values=None):
    """
    Build a sample data dict and a treeview-ready values list.

    Args:
        sample_id, library_name, barcode_num, barcode_seq: Base fields.
        optional_columns: List of column definition dicts (``[{'name':…}, …]``).
        optional_values: Dict mapping ``column_name → value`` for optional cols.

    Returns:
        ``(sample_data: dict, tree_values: list)``
    """
    sample_data = {
        'Sample_ID': sample_id,
        'Library_name': library_name,
        'Index_Barcode_Num': barcode_num,
        'Index_Barcode_Sequence': barcode_seq,
    }
    tree_values = ['\u2610', sample_id, library_name, barcode_num, barcode_seq]

    for col in (optional_columns or []):
        val = (optional_values or {}).get(col['name'], '')
        sample_data[col['name']] = val
        tree_values.append(val)

    return sample_data, tree_values


def find_duplicates(samples):
    """
    Detect duplicate Sample_IDs and Index_Barcode_Nums.

    Args:
        samples: Iterable of dicts with at least ``Sample_ID`` and
                 ``Index_Barcode_Num`` keys.

    Returns:
        ``{'sample_id_duplicates': [str, …], 'barcode_duplicates': [str, …]}``
    """
    sample_ids = {}
    barcodes = {}

    for s in samples:
        sid = s.get('Sample_ID', '')
        bc = s.get('Index_Barcode_Num', '')
        if sid:
            sample_ids[sid] = sample_ids.get(sid, 0) + 1
        if bc:
            barcodes[bc] = barcodes.get(bc, 0) + 1

    return {
        'sample_id_duplicates': [k for k, v in sample_ids.items() if v > 1],
        'barcode_duplicates': [k for k, v in barcodes.items() if v > 1],
    }
