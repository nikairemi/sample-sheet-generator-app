# Ultima UG100 Sample Sheet Generator

A robust, production-ready GUI application for generating sample sheets for sequencing on the Ultima UG100 platform.

## Features

- **Global Metadata Configuration**: 
  - Application selector with "WGS Native" as default
  - Toggleable destinationTag, baseline_version, and CR0ID fields
  - Generate MD5 checksum option (adds output_signature to sample sheet)
  - Inline descriptive help text aligned consistently to the right of each field
  - Descriptions remain visible even when fields are toggled off
  - Settings persistence — toggle states and values are remembered between sessions
- **SMDB Application Integration**:
  - Download enriched application data directly from the UMA/SMDB platform
  - Toggle between baseline (local CSV) and SMDB-sourced application lists
  - Baseline version becomes a dropdown of available versions per application when using SMDB data
  - Application descriptions show sequencing recipe, analysis recipe, and barcode schema from SMDB fields
  - Descriptions update dynamically when a different baseline version is selected
  - Configurable SMDB API base URL (persisted between sessions)
- **Sample Management**: Add and remove samples in a tabular format
- **Inline Editing**: Double-click any cell in the samples table to edit directly (no popup dialogs)
- **Multi-Select Editing**: Select multiple rows and bulk-edit optional column values at once
- **Barcode Management**: Auto-fill barcode sequences from a configurable database
- **Duplicate Detection**: Automatically highlights duplicate Sample IDs and barcodes in real-time, with a red error notice at the bottom of the GUI
- **Undo / Redo**: Ctrl+Z undoes inline edits, sample additions, pastes, imports, and removals; Ctrl+Y redoes them
- **Sample Counter**: Dynamic status bar shows the current number of samples in the table
- **Optional Columns**: Add custom columns like application_type and sample_by_barcode
- **Smart Auto-Population**: 
  - Application types automatically populate based on selected application
  - Pasted/imported samples inherit application_type from Global settings
  - New samples retain application_type and barcode between entries for quick sequential adding
- **Import/Export**: 
  - Import from UG100 sample sheets (supports [Global]/[Samples] sections in any order)
  - Auto-detects and populates Global section fields from imported CSV
  - Auto-creates optional columns found in imported CSV
  - Paste multiple samples from clipboard (Excel/spreadsheet compatible)
  - Export complete sample sheets in proper UG100 format
- **Configurable**: Manage applications, destinations, and barcodes via CSV files
- **Robust Path Handling**: Config folder is always found relative to package installation
- **Professional Package Structure**: Proper Python package with installable setup
- **Menu Bar**: File/Edit/Help menu bar with keyboard shortcut hints for Import, Export, Undo/Redo, and About
- **Import Validation**: Warning shown when an imported CSV is missing required columns
- **Internal Barcode Mode**: 
  - Toggle between external (Z####) and internal (UG-###) barcode IDs via Edit menu
  - Automatically available when `internalbarcodes.csv` is present in the config folder
  - Smart bidirectional conversion with validation for barcodes without external equivalents
  - When converting from internal to external, samples with no Z equivalent are preserved with a warning popup
  - Dropdown menus instantly update to show the appropriate barcode set for the current mode
  - Mode state is persisted between sessions
- **Undo Stack Cap**: Undo/redo history capped at 50 steps to prevent unbounded memory use

## Requirements

- Python 3.6 or higher
- tkinter (usually included with Python)
  - Windows/macOS: Included by default
  - Linux: May need to install separately: `sudo apt-get install python3-tk`
- `requests` (for SMDB download feature)
- `urllib3` (for SMDB download feature)

> **Note on `python` vs `python3`:** On **Windows**, the command is typically `python` and `pip`. On **macOS/Linux**, use `python3` and `pip3`. The examples below show both — use whichever works on your system.

## Installation

### Option 1: Install as a Package (Recommended)

```bash
# Clone or download this repository
cd sample-sheet-generator-app

# Install in development mode (editable)
pip install -e .       # Windows
pip3 install -e .      # macOS / Linux

# Or install as a regular package
pip install .          # Windows
pip3 install .         # macOS / Linux
```

After installation, you can run the application from anywhere:

```bash
# Run via command line entry point
ssgen

# Or run as a Python module
python -m sample_sheet_generator    # Windows
python3 -m sample_sheet_generator   # macOS / Linux
```

### Option 2: Run Directly Without Installation

> **Important:** You must run from the **repository root** folder (the one containing `run.py`), not from inside `sample_sheet_generator/`.

```bash
cd sample-sheet-generator-app

# Install dependency (one-time)
pip install requests       # Windows
pip3 install requests      # macOS / Linux

# Launch
python -m sample_sheet_generator    # Windows
python3 -m sample_sheet_generator   # macOS / Linux
```

Or simply double-click `run.py` (requires `requests` to be installed).

## Package Structure

```
sample-sheet-generator-app/
├── README.md                         # This file
├── QUICKSTART.md                     # Quick start guide
├── LICENSE                           # MIT license
├── setup.py                          # Installation script
├── requirements.txt                  # Dependencies (minimal)
├── run.py                            # Standalone launcher
├── .gitignore                        # Git ignore patterns
│
├── scripts/                         # Build & launch utilities
│   ├── build_exe.py                 # PyInstaller build script
│   └── Start Sample Sheet Generator.bat  # Windows double-click launcher
│
├── tests/                           # Test suite (v1.5: unified unittest-based)
│   ├── test_app.py                  # Integration & stress tests
│   ├── test_barcode.py              # Barcode conversion & detection tests
│   ├── test_validation.py           # Sample ID & library name validation tests
│   ├── test_ui.py                   # Dropdown consistency & mode switching tests
│   └── test_services.py             # Unit tests for services (sample, io, undo, etc.)
│
└── sample_sheet_generator/          # Main package
    ├── __init__.py                  # Package initialization
    ├── constants.py                 # Centralised constants — column names, glyphs, defaults
    ├── __main__.py                  # Entry point for -m execution
    ├── app.py                       # Thin compositor — wires panels & callbacks
    ├── data_manager.py              # Facade for CSV config loading (via loader services)
    ├── smdb_downloader.py           # SMDB application downloader with error logging
    │
    ├── widgets/                     # Reusable UI components
    │   ├── __init__.py
    │   ├── autocomplete_combobox.py # Searchable dropdown with filtering popup
    │   ├── dialogs.py               # Custom column dialog
    │   └── toggle_field.py          # Checkbox-toggled field widget
    │
    ├── panels/                      # Main UI panels
    │   ├── __init__.py
    │   ├── global_section.py        # [Global] metadata panel
    │   ├── column_management.py     # Optional columns manager
    │   ├── samples_section.py       # [Samples] table & input row
    │   └── inline_edit.py           # Double-click cell editing engine
    │
    ├── services/                    # Pure business-logic services (v1.5: expanded)
    │   ├── __init__.py
    │   ├── barcode_conversion_service.py  # Z↔UG barcode conversion & detection
    │   ├── barcode_loader.py             # Barcode CSV loading with bidirectional mapping
    │   ├── application_loader.py         # Application CSV loading (multi-encoding & SMDB)
    │   ├── undo_service.py               # UndoRedoStack class for undo/redo
    │   ├── io_service.py                 # CSV import/export & clipboard parsing
    │   ├── sample_service.py             # Sample building & duplicate detection
    │   └── settings_service.py           # Settings load/save (JSON)
    │
    └── config/                      # Configuration files
        ├── baseline_applications.csv # Default application definitions
        ├── applications.csv         # SMDB-downloaded applications (created on demand)
        ├── barcodes.csv             # External barcode sequences
        ├── internalbarcodes.csv     # Internal barcode sequences (optional)
        ├── destinations.csv         # Destination options
        └── settings.json            # Auto-saved user preferences
```

## Usage

### Basic Workflow

1. **Configure Global Settings**: 
   - Application defaults to "WGS Native" — change as needed
   - Toggle destinationTag on/off with its checkbox (excluded from export when off)
   - Toggle baseline_version and CR0ID on/off as needed
   - Check "Generate MD5 checksum" to include output_signature in the exported sheet
   - Descriptive help text appears to the right of each field
   - Toggle "Use SMDB Applications" to switch to SMDB-sourced application data (must download first)
   - Click "Download Applications from SMDB" to fetch the latest applications from the UMA platform

2. **Add Samples**: 
   - Enter sample information manually, or
   - Click "Import from UG Sample Sheet" to import an existing sample sheet, or
   - Paste from Excel/spreadsheet (Ctrl+V)

3. **Edit Samples Inline**:
   - Double-click any cell in the samples table to edit it directly
   - Dropdowns appear for barcode and optional column selections
   - Press Enter to confirm, Tab to move to next cell, Escape to cancel
   - Check multiple rows using checkboxes and double-click an optional column to bulk-edit

3. **Manage Optional Columns**:
   - Add `application_type` for workflow-specific processing
   - Add `sample_by_barcode` checkbox column
   - Add custom columns as needed

4. **Validate**:
   - Duplicate Sample IDs and barcodes are highlighted in red
   - Must fix duplicates before export

5. **Export**:
   - Click "Export Sample Sheet" to save as CSV
   - Output format is compatible with UG100 sequencer

### Configuration Management

Configuration files are stored in `sample_sheet_generator/config/`:

- **baseline_applications.csv**: Default application definitions with descriptions and types
- **applications.csv**: SMDB-downloaded applications (created when you click "Download Applications from SMDB")
- **barcodes.csv**: Barcode numbers and their sequences
- **destinations.csv**: Available output destinations
- **settings.json**: Auto-saved user preferences (toggle states, SMDB URL, etc.)

Click "Manage Config Files" in the application to open the config folder in your file explorer.

## Creating a Standalone Executable

To create a standalone .exe file (Windows) for users without Python:

### Easy Method (Recommended)

```bash
python3 scripts/build_exe.py    # macOS / Linux
python scripts/build_exe.py     # Windows
```

This automated script will:
- Check for and install PyInstaller if needed
- Build a complete executable with all dependencies
- Output to `Sample Sheet Generator/` folder
- Automatically clean up temporary build files

The resulting folder can be distributed to users who don't have Python installed.

### Manual Method (Advanced)

```bash
pip install pyinstaller
pyinstaller --onedir --windowed --name "Sample Sheet Generator" --add-data "sample_sheet_generator;sample_sheet_generator" run.py
```

See [QUICKSTART.md](QUICKSTART.md) for more detailed instructions.

## Development

### Running Tests

```bash
# Install development dependencies (if not already installed)
pip install -e .           # Windows
pip3 install -e .          # macOS / Linux

# Run tests (uses unittest)
python -m unittest discover tests/ -v    # Windows
python3 -m unittest discover tests/ -v   # macOS / Linux

# Or run a specific test file
python -m unittest tests.test_barcode    # Windows
python3 -m unittest tests.test_barcode   # macOS / Linux
```

### Code Structure

The application uses a modular, service-oriented architecture with separated concerns:

- **`app.py`**: Thin compositor — creates panels, wires callbacks, handles export
- **`data_manager.py`**: Facade for loading configuration CSVs (applications, barcodes, destinations) via specialized loader services
- **`smdb_downloader.py`**: Downloads application data from UMA/SMDB platform with error logging
- **`__main__.py`**: Entry point for `python -m` execution
- **`__init__.py`**: Package metadata and exports

**`widgets/`** — Reusable UI components:
- `autocomplete_combobox.py`: Searchable dropdown with type-to-filter popup
- `dialogs.py`: Custom column definition dialog
- `toggle_field.py`: Checkbox-toggled field widget (for optional Global fields)

**`panels/`** — Main UI sections:
- `global_section.py`: [Global] metadata (application, destination, CR0ID, etc.)
- `column_management.py`: Add/remove optional sample columns
- `samples_section.py`: [Samples] table, input row, import/paste
- `inline_edit.py`: Double-click cell editing engine with multi-select support

**`services/`** — Pure business logic (no UI):
- `barcode_conversion_service.py`: Z↔UG barcode conversion and internal barcode detection
- `barcode_loader.py`: External and internal barcode CSV loading with bidirectional mapping
- `application_loader.py`: Application CSV loading with multi-encoding support and SMDB parsing
- `undo_service.py`: Reusable UndoRedoStack class for undo/redo functionality
- `io_service.py`: CSV import/export and clipboard paste parsing (with import validation)
- `sample_service.py`: Sample dict building and duplicate detection
- `settings_service.py`: JSON settings load/save

**`constants.py`** — Centralised magic-string elimination. All column names (`COL_SAMPLE_ID`, `COL_BARCODE_NUM`, …), checkbox glyphs (`CHECK_ON`/`CHECK_OFF`), defaults (`DEFAULT_APPLICATION`, `CUSTOM_APPLICATION`), and limits (`MAX_UNDO_DEPTH`) live here. Import from any module instead of repeating string literals.

## License

MIT License - See LICENSE file for details

## Author

Nika Iremadze
Date: February 20, 2026

## Version History

### 1.5.0 (February 20, 2026)
- **Architectural Refactoring**: Major code cleanup and service layer extraction for improved maintainability
  - **New barcode_conversion_service.py**: Pure functions for Z↔UG barcode conversion (`convert_z_to_ug()`, `convert_ug_to_z()`, `detect_internal_barcodes()`, `count_internal_barcodes()`)
  - **New undo_service.py**: Reusable `UndoRedoStack` class with automatic pruning (maxlen=50), replacing inline deque code
  - **New application_loader.py**: Application CSV loading with multi-encoding support and SMDB format parsing
  - **New barcode_loader.py**: External and internal barcode CSV loading with bidirectional mapping
  - **DataManager refactored**: Now a lean facade delegating to specialized loader services
- **Improved Error Handling**: SMDB downloader now logs warnings instead of silently swallowing exceptions
- **Test Consolidation**: Reorganized 9 test files into 5 focused test modules:
  - `test_barcode.py`: All barcode conversion and detection tests
  - `test_validation.py`: Sample ID and library name validation tests
  - `test_ui.py`: Dropdown consistency and mode switching tests
  - `test_services.py`: Service layer unit tests including new UndoRedoStack tests
  - `test_app.py`: Integration and stress tests
- **Code Documentation**: Comprehensive inline comments added to all new service modules with usage examples

### 1.4.2 (February 19, 2026)
- **Bug Fix: Baseline Version Application Type Update**: Fixed issue where changing baseline version in SMDB mode did not dynamically update the application_type field in the samples input area
  - Added version-specific application type storage: `application_version_types` dictionary maps (app_name, version) → application_type
  - GlobalSection now has `get_baseline_version()` method
  - SamplesSection.update_application_type() now accepts optional version parameter and checks version-specific types first
  - Application type now updates immediately when users change baseline version
- **Bug Fix: SMDB v1.9.0.0 Sequencing Recipe**: Applications with version 1.9.0.0 now display the actual value from the "Param - Seq - V - Recipe" column when "Param - Seq - V - Customrecipe" is blank
  - DataManager now checks both Customrecipe and Recipe columns for sequencing recipe values
  - Version 1.9.0.0 applications display the Recipe field value instead of showing nothing

### 1.4.1 (February 19, 2026)
- **Numeric Barcode Auto-Conversion**: Bare numbers (e.g., "121") are now automatically converted to internal barcode format ("UG-121") when pasting or importing samples
  - Works in both paste operations and CSV file imports
  - Properly formatted barcodes (UG-###, Z####) are left unchanged
  - Sequences auto-fill from the internal barcode database after conversion
  - Eliminates the need for manual barcode ID reformatting
- **Smart Internal Barcode Detection**: When internal barcodes (UG-###) are detected during paste/import while internal mode is OFF:
  - User is prompted to either enable internal barcode mode or convert to Z#### format
  - Selecting "Yes" automatically enables internal mode and preserves the UG-### identifiers
  - Selecting "No" attempts bidirectional conversion to Z#### with warnings for unconvertible barcodes
  - Shows helpful dialog messages explaining what will happen
- **Enhanced Clipboard/Import Logic**:
  - `parse_clipboard()` now accepts `barcodes_internal` dictionary for dual-format support
  - Import logic normalizes all barcode numbers before sequence auto-fill
  - Bidirectional barcode conversion with comprehensive validation
- **Documentation Updates**:
  - QUICKSTART.md expanded with numeric barcode conversion examples
  - Enhanced internal barcode mode section with practical workflows
  - Added new section on automatic barcode format normalization

### 1.4.0 (February 19, 2026)
- **Internal Barcode Mode**: New Edit menu toggle to switch between external (Z####) and internal (UG-###) barcode identifiers
  - Feature only available when `internalbarcodes.csv` is present in the config folder
  - Bidirectional conversion with smart validation — samples with no Z equivalent are preserved during conversion
  - All dropdown menus (input row and inline editor) instantly reflect the current barcode mode
  - Conversion warning popup lists any samples that cannot be converted due to missing equivalents
  - Mode state is persisted in settings and restored on app launch
- **Window positioning**: Application window now reliably opens on top of other windows on macOS using platform-specific activation
- **Debug logging**: Enhanced logging for internal barcode mode toggle and conversion operations

### 1.3.6 (February 18, 2026)
- **Autocomplete popup focus fix**: Fixed macOS issue where UI froze after selecting from the barcode autocomplete dropdown — now properly returns focus to the main window
- **Barcode validation**: Added double-check when adding samples to ensure Index_Barcode_Num matches Index_Barcode_Sequence from the lookup table, auto-correcting if out of sync
- **Inline editor robustness**: Barcode selection in inline editor now correctly auto-fills sequence even when typed directly without dropdown selection

### 1.3.5 (February 18, 2026)
- **[Header] section in exports**: All exported sample sheets now include a [Header] section with Author (system username), Build Version, and Date (format: field in column 1, value in column 2)
- **Help menu improvements**: Help menu now offers "Instructions" (user-friendly step-by-step guide), "ReadMe File" (full technical documentation), and "Restart App" (recovery option for freezes with confirmation dialog)
- **Import robustness**: Non-ASCII character handling improved — file read with latin-1 fallback, characters removed, and user notified of field count affected
- **Export robustness**: [Samples] section enforces ASCII-only characters; all exported data sanitized before writing
- **Custom instructions**: New in-app Instructions guide written in plain language for beginners
- **UI enhancements**: 
  - Global section description text increased to font size 12 for better readability
  - Treeview row height slightly increased (24px) for improved appearance

### 1.3.4 (February 17, 2026)

- **Lowpass Twist Expansion Improved**: Sample sheet expansion for lowpass_twist_v2 now triggers automatically if the selected application in the Global section has lowpass_twist_v2 as its default application_type, even if the optional column is not present.
- **Clipboard Compatibility**: Paste feature now works reliably with Python 3.13 and newer, using a robust clipboard access method.
- **Bug Fixes & UI Improvements**: Undo/Redo and Paste menu actions are fully functional regardless of button visibility.

### 1.3.3 (February 17, 2026)
- **UI cleanup:** Removed Import UG Sample Sheet, Paste Samples, and Manage Config Files buttons from the GUI for a cleaner interface.
- **Mac multi-monitor fix:** Dialogs (e.g., Download Applications from SMDB) now open centered relative to the main window, not the primary screen, preventing off-screen issues and window-following bugs on macOS.

### 1.3.2 (February 17, 2026)
- **Centralised constants** (`constants.py`): All column names, checkbox glyphs, default values, and limits extracted into a single module — eliminates magic-string typos across the codebase
- **Application-wide logging**: `logging` module wired into `app.py`, `data_manager.py`, `settings_service.py`, and `io_service.py`; replace all `print()` debug statements
- **Menu bar**: File (Import CSV, Export, Open Config, Exit), Edit (Undo Ctrl+Z, Redo Ctrl+Y, Paste Ctrl+V), and Help (About) menus added to the main window
- **Undo stack cap**: Undo/redo history capped at 50 entries using `collections.deque(maxlen=50)` to prevent unbounded memory growth
- **Import column validation**: CSV import now warns when required columns (`Sample_ID`, `Library_name`, `Index_Barcode_Num`, `Index_Barcode_Sequence`) are missing, logging the issue rather than silently failing
- **Type hints**: Full `typing` annotations added to all functions in `sample_service.py` and `io_service.py`
- **Unit tests** (`tests/test_services.py`): New test suite covering `validate_sample_id`, `build_sample_data`, `find_duplicates`, and `parse_clipboard`
- **Error handling improvements** in `settings_service.py`: Specific exception types (`json.JSONDecodeError`, `PermissionError`, `OSError`) replace bare `except` blocks; validates loaded data is a dict before use
- **Constants wired across all panels**: `inline_edit.py`, `samples_section.py`, and `global_section.py` now import and use constants throughout — no more raw column-name strings in UI code

### 1.3.1.1 (February 17, 2026)
- **Bold description labels**: SMDB application description labels (Sequencing Recipe, Analysis Recipe, Barcode Schema) are now rendered in bold for better readability

### 1.3.1 (February 17, 2026)
- **Duplicate error notice**: Red status text at the bottom of the GUI displays which Sample IDs and Barcodes are duplicated — no more guessing from row highlights alone
- **Sample counter**: Dynamic "Samples: N" counter in the status bar shows the current number of samples in the table
- **Undo / Redo (Ctrl+Z / Ctrl+Y)**: Full undo and redo support for inline cell edits, sample additions, pastes, imports, and row removals — replaces the old undo button with standard keyboard shortcuts
- **SMDB application descriptions**: When using SMDB applications, the description label shows Sequencing Recipe, Analysis Recipe, and Barcode Schema sourced from SMDB fields
- **Version-aware descriptions**: Selecting a different baseline version updates the application description to reflect that version's specific recipe and barcode schema attributes

### 1.3.0 (February 17, 2026)
- **Modular architecture**: Refactored monolithic `app.py` (~2,100 lines) into a clean multi-module structure with `widgets/`, `panels/`, and `services/` subpackages — `app.py` is now a slim ~200-line compositor
- **Read-only barcode sequence**: The Index_Barcode_Sequence field is now read-only — it auto-fills from the selected barcode and cannot be manually edited (input row or inline editor)
- **BOM-safe CSV import**: Importing Excel-exported CSV files with a UTF-8 BOM no longer silently skips the [Global] section
- **Import column sync fix**: Custom optional columns found during CSV import now immediately appear in the Active Columns display (previously required toggling a column to refresh)
- **Comprehensive code documentation**: Added clear docstrings and inline comments across all modules

### 1.2.1 (February 17, 2026)
- **Checkbox-based sample selection**: Replaced Ctrl+Click/Shift+Click multi-select with a dedicated checkbox column (☐/☑) for easier row selection
- **Select All / Deselect All buttons**: Quickly check or uncheck all samples in the table
- **Searchable dropdowns**: All dropdown fields now support typing to filter options with a custom autocomplete popup that doesn't steal focus
- **Improved inline editing stability**: Inline editors now dismiss via click-outside detection instead of unreliable FocusOut events
- **Unicode sanitization**: Corrupted characters (U+FFFD) from SMDB-sourced CSV data are automatically cleaned at load time

### 1.2.0 (February 17, 2026)
- **SMDB Application Integration**: Download enriched application data directly from UMA/SMDB
  - New "Download Applications from SMDB" button in the [Global] section
  - Credential dialog with email/password authentication
  - Background download with real-time progress updates
- **Use SMDB Applications toggle**: Switch between baseline (local CSV) and SMDB-sourced application lists
  - When enabled, application names come from SMDB's `Application Name` column
  - `application_type` maps to `Param - Analysis - Applicationtype`
  - `description` column is not available in SMDB mode
- **Baseline version dropdown**: When SMDB mode is active, baseline_version becomes a dropdown of available versions per application (instead of free-text)
- **Configurable SMDB base URL**: The API URL can be set in the download dialog and is persisted in settings
- **Renamed baseline CSV**: Original `applications.csv` is now `baseline_applications.csv`; `applications.csv` is reserved for SMDB-downloaded data
- **New dependency**: `requests` and `urllib3` added to requirements.txt

### 1.1.1 (February 17, 2026)
- **Generate MD5 checksum**: New checkbox in [Global] section — when enabled, adds `output_signature: enable` column to exported sample sheet
- **Improved description layout**: All field descriptions are now right-aligned at a consistent vertical line for a cleaner look
- **Persistent descriptions**: Descriptive help text remains visible even when fields are toggled off
- **Import support for output_signature**: Importing a sample sheet with `output_signature: enable` auto-checks the MD5 checkbox
- **Multi-select double-click fix**: Selecting multiple rows and double-clicking an optional column no longer deselects everything
- **Cross-platform build**: `build_exe.py` now supports macOS (.app bundle) in addition to Windows (.exe)
- **Project reorganization**: Tests moved to `tests/`, build scripts moved to `scripts/` for a cleaner root folder

### 1.1.0 (February 17, 2026)
- **Inline cell editing**: Double-click any cell in the samples table to edit directly — no more popup dialogs
- **Multi-select bulk editing**: Select multiple rows and change optional column values for all at once
- **Toggleable fields**: destinationTag, baseline_version, and CR0ID can be toggled on/off with checkboxes
- **Descriptive help text**: Inline descriptions appear next to baseline_version and CR0ID fields
- **Settings persistence**: Toggle states, field values, and optional columns are saved and restored between sessions
- **Default application**: App starts with "WGS Native" pre-selected
- **Application moved to top**: Application field is now the first row in the [Global] section
- **Smart field retention**: application_type and barcode values persist between sample entries
- **Import button renamed**: "Import from CSV" → "Import from UG Sample Sheet"
- **Order-independent CSV import**: [Global] and [Samples] sections can appear in any order

### 1.0.1 (February 16, 2026)
- Enhanced CSV import to support UG100 sample sheet format with [Global] and [Samples] sections
- Auto-populate Global section fields (application, destinationTag, CR0ID) from imported CSV
- Auto-detect and create optional columns from imported CSV files
- Improved error reporting for CSV import failures

### 1.0.0 (February 15, 2026)
- Initial release with proper package structure
- Full GUI application for UG100 sample sheet generation
- Configurable via CSV files
- Import/export functionality
- Duplicate detection
- Optional column support

