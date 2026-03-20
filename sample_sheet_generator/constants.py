"""
Constants
=========
Centralised constants for column names, defaults, and labels.
Prevents magic-string typos and makes renaming trivial.
"""

# ── App metadata ────────────────────────────────────────────────────
APP_VERSION = "1.5.3"
APP_TITLE = f"Ultima UG100 Sample Sheet Generator v{APP_VERSION}"
APP_GEOMETRY = "1200x800"

# ── Core sample columns (order matters for export) ──────────────────
COL_SAMPLE_ID = "Sample_ID"
COL_LIBRARY_NAME = "Library_name"
COL_BARCODE_NUM = "Index_Barcode_Num"
COL_BARCODE_SEQ = "Index_Barcode_Sequence"

CORE_COLUMNS = (COL_SAMPLE_ID, COL_LIBRARY_NAME, COL_BARCODE_NUM, COL_BARCODE_SEQ)

# Tree checkbox column
COL_SELECT = "Select"

# Checkbox glyphs
CHECK_ON = "\u2611"   # ☑
CHECK_OFF = "\u2610"  # ☐

# ── Well-known optional columns ─────────────────────────────────────
COL_APP_TYPE = "application_type"
COL_SAMPLE_BY_BARCODE = "sample_by_barcode"

# ── Global section field keys ───────────────────────────────────────
GLOBAL_APPLICATION = "application"
GLOBAL_DESTINATION = "destinationTag"
GLOBAL_BASELINE = "baseline_version"
GLOBAL_CR0ID = "CR0ID"
GLOBAL_OUTPUT_SIG = "output_signature"
GLOBAL_MAX = "Max"

# ── Defaults ────────────────────────────────────────────────────────
DEFAULT_APPLICATION = "WGS Native"
CUSTOM_APPLICATION = "Custom (Enter manually)"
CUSTOM_DESTINATION = "Custom"

# ── Undo / Redo limits ──────────────────────────────────────────────
MAX_UNDO_DEPTH = 50

# ── Settings file name ──────────────────────────────────────────────
SETTINGS_FILENAME = "settings.json"

# ── CSV file names ──────────────────────────────────────────────────
CSV_BASELINE_APPS = "baseline_applications.csv"
CSV_SMDB_APPS = "applications.csv"
CSV_BARCODES = "barcodes.csv"
CSV_INTERNAL_BARCODES = "internalbarcodes.csv"
CSV_DESTINATIONS = "destinations.csv"

# ── Logging ─────────────────────────────────────────────────────────
LOG_FORMAT = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
LOG_FILENAME = "sample_sheet_generator.log"
