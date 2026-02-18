"""
IO Service
==========
Import / export / clipboard parsing logic.
Pure functions — no tkinter widgets.
"""

import csv
import io

from .sample_service import validate_sample_id


# ======================================================================
# EXPORT
# ======================================================================

def export_sample_sheet(filepath, global_data, samples, optional_columns):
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
    """
    with open(filepath, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)

        # --- [Global] section: header row + value row ---
        global_headers = list(global_data.keys())
        global_values = list(global_data.values())

        writer.writerow(["[Global]"] + [""] * max(0, len(global_headers) - 1))
        writer.writerow(global_headers + [""])
        writer.writerow(global_values + [""])

        # --- [Samples] section: column headers then one row per sample ---
        sample_headers = [
            "Sample_ID", "Library_name",
            "Index_Barcode_Num", "Index_Barcode_Sequence",
        ]
        for col in optional_columns:
            sample_headers.append(col['name'])

        writer.writerow(["[Samples]"] + [""] * max(0, len(sample_headers) - 1))
        writer.writerow(sample_headers)

        for sample in samples:
            row = [
                sample.get('Sample_ID', ''),
                sample.get('Library_name', ''),
                sample.get('Index_Barcode_Num', ''),
                sample.get('Index_Barcode_Sequence', ''),
            ]
            for col in optional_columns:
                row.append(sample.get(col['name'], ''))
            writer.writerow(row)


# ======================================================================
# IMPORT CSV
# ======================================================================

def parse_import_csv(filepath):
    """
    Parse a UG-style sample sheet CSV.

    Returns:
        ``(global_data: dict, samples: list[dict], extra_columns: list[str])``

        *extra_columns* contains header names found in [Samples] that are
        NOT the four base columns (useful for auto-creating optional cols).

    Raises:
        ``FileNotFoundError``, ``ValueError`` on structural problems.
    """
    # utf-8-sig strips a leading BOM if present (common in Excel-exported CSVs)
    with open(filepath, 'r', newline='', encoding='utf-8-sig') as f:
        lines = f.readlines()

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
    base_columns = {'Sample_ID', 'Library_name', 'Index_Barcode_Num',
                    'Index_Barcode_Sequence'}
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

            for row in reader:
                sid = row.get('Sample_ID', '').strip()
                if not sid:
                    continue
                if not validate_sample_id(sid):
                    continue

                sample = {
                    'Sample_ID': sid,
                    'Library_name': row.get('Library_name', '').strip(),
                    'Index_Barcode_Num': row.get('Index_Barcode_Num', '').strip(),
                    'Index_Barcode_Sequence': row.get('Index_Barcode_Sequence', '').strip(),
                }
                for col in extra_columns:
                    sample[col] = row.get(col, '').strip()

                samples.append(sample)

    return global_data, samples, extra_columns


# ======================================================================
# CLIPBOARD PASTE
# ======================================================================

def parse_clipboard(text, barcodes=None, optional_columns=None,
                    application_types=None, current_app=''):
    """
    Parse tab-or-comma-separated clipboard text into sample dicts.

    Args:
        text: Raw clipboard string.
        barcodes: ``{barcode_num: sequence}`` mapping for auto-fill.
        optional_columns: List of optional column defs.
        application_types: ``{app_name: type}`` mapping.
        current_app: Currently selected application name.

    Returns:
        ``(added: list[dict], skipped: int)``
    """
    barcodes = barcodes or {}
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

        if not sample_id:
            skipped += 1
            continue
        if not validate_sample_id(sample_id):
            skipped += 1
            continue

        # Auto-fill barcode sequence from lookup table if not provided
        if barcode_num and not barcode_seq:
            barcode_seq = barcodes.get(barcode_num, '')

        sample = {
            'Sample_ID': sample_id,
            'Library_name': library_name,
            'Index_Barcode_Num': barcode_num,
            'Index_Barcode_Sequence': barcode_seq,
        }

        # Map remaining clipboard columns to optional column definitions
        for idx, col in enumerate(optional_columns):
            col_value = values[4 + idx] if (4 + idx) < len(values) else ''
            # Auto-fill application_type from current selection if missing
            if col['name'] == 'application_type' and not col_value:
                col_value = application_types.get(current_app, '')
            sample[col['name']] = col_value

        added.append(sample)

    return added, skipped
