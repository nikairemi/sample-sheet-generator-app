"""
IO Service
==========
Import / export / clipboard parsing logic.
Pure functions — no tkinter widgets.
"""

import csv
import io
import logging
import getpass
from datetime import datetime
from typing import Dict, List, Optional, Tuple

from .sample_service import validate_sample_id
from ..constants import (
    COL_SAMPLE_ID, COL_LIBRARY_NAME, COL_BARCODE_NUM, COL_BARCODE_SEQ,
    CORE_COLUMNS, COL_APP_TYPE, GLOBAL_APPLICATION, APP_VERSION,
)
from .expand_twist_lowpass import expand_samples_for_lowpass_twist

logger = logging.getLogger(__name__)


# ======================================================================
# EXPORT
# ======================================================================

def _write_header_section(writer):
    """Write [Header] section with Author, Date, and Build Version."""
    try:
        author = getpass.getuser()
    except Exception:
        author = "Unknown"
    
    date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    build_version = APP_VERSION
    
    writer.writerow(["[Header]"])
    writer.writerow(["Author", author])
    writer.writerow(["SSGen Build Version", build_version])
    writer.writerow(["Date", date])
    writer.writerow([])  # Blank line after header

def export_sample_sheet(
    filepath: str,
    global_data: Dict[str, str],
    samples: List[Dict[str, str]],
    optional_columns: List[Dict],
    application_types: Optional[Dict[str, str]] = None,
) -> None:
    """
    Write a complete sample sheet CSV to *filepath*.

    Args:
        filepath: Destination file path.
        global_data: Dict of global section key/value pairs.
                     Keys are the CSV column names (e.g. ``destinationTag``,
                     ``application``, ``baseline_version``, ``CR0ID``,
                     ``output_signature``).
        samples: List of sample dicts.
        optional_columns: List of optional column defs ``[{'name':…}, …]``.
        application_types: Optional dict mapping application name to its
                           default application_type (from DataManager).
    """

    # Determine application_type:
    # 1. Check if samples have an application_type optional column
    # 2. Fall back to the global application's default type via application_types lookup
    has_app_type_col = any(col.get('name') == COL_APP_TYPE for col in optional_columns)

    app_type = None
    if has_app_type_col and samples:
        # Use the value from the first sample's application_type column
        app_type = samples[0].get(COL_APP_TYPE) or None
    if not app_type and application_types:
        # Fall back to the global application's default application_type
        global_app_name = global_data.get(GLOBAL_APPLICATION, '')
        app_type = application_types.get(global_app_name) or None

    if app_type == "lowpass_twist_v2":
        # Use the special expansion logic
        global_lines, expanded_sample_lines = expand_samples_for_lowpass_twist(global_data, samples)
        with open(filepath, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            _write_header_section(writer)
            for row in global_lines:
                writer.writerow(row)
            for row in expanded_sample_lines:
                writer.writerow(row)
        logger.info("Exported expanded lowpass_twist_v2 sample sheet to %s", filepath)
        return

    # Default export logic
    with open(filepath, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)

        # --- [Header] section ---
        _write_header_section(writer)

        # --- [Global] section: header row + value row ---
        global_headers = list(global_data.keys())
        global_values = list(global_data.values())

        writer.writerow(["[Global]"] + [""] * max(0, len(global_headers) - 1))
        writer.writerow(global_headers + [""])
        writer.writerow(global_values + [""])

        # --- [Samples] section: column headers then one row per sample ---
        sample_headers = list(CORE_COLUMNS)
        for col in optional_columns:
            sample_headers.append(col['name'])

        writer.writerow(["[Samples]"] + [""] * max(0, len(sample_headers) - 1))
        writer.writerow(sample_headers)

        for sample in samples:

                def to_ascii(val):
                    if not isinstance(val, str):
                        val = str(val)
                    # Remove or replace non-ASCII characters
                    return val.encode('ascii', errors='ignore').decode('ascii')

                row = [
                    to_ascii(sample.get(COL_SAMPLE_ID, '')),
                    to_ascii(sample.get(COL_LIBRARY_NAME, '')),
                    to_ascii(sample.get(COL_BARCODE_NUM, '')),
                    to_ascii(sample.get(COL_BARCODE_SEQ, '')),
                ]
                for col in optional_columns:
                    row.append(to_ascii(sample.get(col['name'], '')))
                writer.writerow(row)


# ======================================================================
# IMPORT CSV
# ======================================================================

def parse_import_csv(filepath: str) -> Tuple[Dict[str, str], List[Dict[str, str]], List[str], bool]:
    """
    Parse a UG-style sample sheet CSV.

    Returns:
        ``(global_data: dict, samples: list[dict], extra_columns: list[str], non_ascii_removed: bool)``

        *extra_columns* contains header names found in [Samples] that are
        NOT the four base columns (useful for auto-creating optional cols).

    Raises:
        ``FileNotFoundError``, ``ValueError`` on structural problems.
    """
    # Try utf-8-sig first, fallback to latin-1 if needed
    non_ascii_removed = False
    affected_sample_ids = []
    try:
        with open(filepath, 'r', newline='', encoding='utf-8-sig') as f:
            lines = f.readlines()
    except UnicodeDecodeError:
        with open(filepath, 'r', newline='', encoding='latin-1') as f:
            lines = f.readlines()
        non_ascii_removed = True

    # First pass: locate section headers (order-independent —
    # [Global] and [Samples] can appear in any order in the file)
    global_start = None
    samples_start = None

    for idx, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith('[Global]'):
            global_start = idx + 1
        elif stripped.startswith('[Samples]'):
            samples_start = idx + 1

    # --- Parse [Global]: first non-empty line after header is column names,
    #     second line is the values ---
    global_data = {}
    if global_start is not None:
        for j in range(global_start, len(lines)):
            stripped = lines[j].strip()
            if not stripped or stripped.startswith('['):
                break
            header_row = list(csv.reader([lines[j]]))[0]
            if j + 1 < len(lines) and not lines[j + 1].strip().startswith('['):
                value_row = list(csv.reader([lines[j + 1]]))[0]
                for k, header in enumerate(header_row):
                    if header and k < len(value_row):
                        global_data[header] = value_row[k]
            break

    # --- Parse [Samples] ---
    # --- Parse [Samples]: uses csv.DictReader for flexible column mapping ---
    base_columns = set(CORE_COLUMNS)
    samples = []
    extra_columns = []  # headers not in base_columns (auto-detect optional cols)

    if samples_start is not None:
        sample_lines = []
        for i in range(samples_start, len(lines)):
            stripped = lines[i].strip()
            if stripped.startswith('['):
                break
            if stripped:
                sample_lines.append(lines[i])

        if sample_lines:
            reader = csv.DictReader(sample_lines)
            csv_headers = list(reader.fieldnames or [])
            extra_columns = [h for h in csv_headers if h not in base_columns]

            affected_field_count = 0
            for row in reader:
                ascii_row = {}
                for k, v in row.items():
                    v = v.strip() if isinstance(v, str) else v
                    v_ascii = v.encode('ascii', errors='ignore').decode('ascii') if isinstance(v, str) else v
                    ascii_row[k] = v_ascii
                    if v != v_ascii:
                        affected_field_count += 1
                sid_ascii = ascii_row.get(COL_SAMPLE_ID, '')
                if not sid_ascii:
                    continue
                # Allow all rows - validation highlighting will show issues

                sample = {
                    COL_SAMPLE_ID: sid_ascii,
                    COL_LIBRARY_NAME: ascii_row.get(COL_LIBRARY_NAME, ''),
                    COL_BARCODE_NUM: ascii_row.get(COL_BARCODE_NUM, ''),
                    COL_BARCODE_SEQ: ascii_row.get(COL_BARCODE_SEQ, ''),
                }
                for col in extra_columns:
                    sample[col] = ascii_row.get(col, '')

                samples.append(sample)
            affected_sample_ids = affected_field_count

    # Validate required columns exist
    if samples:
        found = set(samples[0].keys())
        missing = set(CORE_COLUMNS) - found
        if missing:
            logger.warning("Imported CSV missing columns: %s", ', '.join(sorted(missing)))

    logger.info("Import complete: %d global fields, %d samples, %d extra columns",
                len(global_data), len(samples), len(extra_columns))
    return global_data, samples, extra_columns, non_ascii_removed, affected_sample_ids


# ======================================================================
# HELPER FUNCTIONS
# ======================================================================

def normalize_barcode_num(barcode_num: str) -> str:
    """
    Normalize barcode number - convert bare numbers to UG-### format.
    
    Args:
        barcode_num: Raw barcode number from input (e.g., "121", "UG-121", "Z0001")
    
    Returns:
        Normalized barcode number (e.g., "121" -> "UG-121")
    
    Examples:
        - "121" -> "UG-121"
        - "UG-121" -> "UG-121" (unchanged)
        - "Z0001" -> "Z0001" (unchanged)
        - "" -> "" (unchanged)
    """
    if not barcode_num:
        return barcode_num
    
    # If it's just digits, convert to UG-### format
    if barcode_num.isdigit():
        return f"UG-{barcode_num}"
    
    # Otherwise return as-is (already has prefix or is invalid)
    return barcode_num


# ======================================================================
# CLIPBOARD PASTE
# ======================================================================

def parse_clipboard(
    text: str,
    barcodes: Optional[Dict[str, str]] = None,
    barcodes_internal: Optional[Dict[str, str]] = None,
    optional_columns: Optional[List[Dict]] = None,
    application_types: Optional[Dict[str, str]] = None,
    current_app: str = '',
) -> Tuple[List[Dict[str, str]], int]:
    """
    Parse tab-or-comma-separated clipboard text into sample dicts.

    Args:
        text: Raw clipboard string.
        barcodes: ``{barcode_num: sequence}`` mapping for auto-fill (Z#### barcodes).
        barcodes_internal: ``{barcode_num: sequence}`` mapping for internal barcodes (UG-### barcodes).
        optional_columns: List of optional column defs.
        application_types: ``{app_name: type}`` mapping.
        current_app: Currently selected application name.

    Returns:
        ``(added: list[dict], skipped: int)``
    """
    barcodes = barcodes or {}
    barcodes_internal = barcodes_internal or {}
    optional_columns = optional_columns or []
    application_types = application_types or {}

    rows = text.strip().split('\n')
    added = []
    skipped = 0

    for row in rows:
        # Support both tab-separated (Excel paste) and comma-separated
        values = row.split('\t') if '\t' in row else row.split(',')
        values = [v.strip() for v in values]

        # Need at least Sample_ID and Library_name
        if len(values) < 2:
            skipped += 1
            continue

        sample_id = values[0] if len(values) > 0 else ''
        library_name = values[1] if len(values) > 1 else ''
        barcode_num = values[2] if len(values) > 2 else ''
        barcode_seq = values[3] if len(values) > 3 else ''

        # Require at least a sample_id (even if invalid - highlighting will show issues)
        if not sample_id:
            skipped += 1
            continue
        # Allow all rows - validation highlighting will show issues

        # Normalize barcode number (convert bare numbers like "121" to "UG-121")
        if barcode_num:
            barcode_num = normalize_barcode_num(barcode_num)

        # Auto-fill barcode sequence from lookup table if not provided
        # Check both standard and internal barcode dictionaries
        if barcode_num and not barcode_seq:
            barcode_seq = barcodes.get(barcode_num, '')
            if not barcode_seq:
                barcode_seq = barcodes_internal.get(barcode_num, '')

        sample = {
            COL_SAMPLE_ID: sample_id,
            COL_LIBRARY_NAME: library_name,
            COL_BARCODE_NUM: barcode_num,
            COL_BARCODE_SEQ: barcode_seq,
        }

        # Map remaining clipboard columns to optional column definitions
        for idx, col in enumerate(optional_columns):
            col_value = values[4 + idx] if (4 + idx) < len(values) else ''
            # Auto-fill application_type from current selection if missing
            if col['name'] == COL_APP_TYPE and not col_value:
                col_value = application_types.get(current_app, '')
            sample[col['name']] = col_value

        added.append(sample)

    return added, skipped
