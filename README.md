# Ultima UG100 Sample Sheet Generator

A robust, production-ready GUI application for generating sample sheets for sequencing on the Ultima UG100 platform.

## Architecture

For a code-navigation and system map tailored for AI agents and developers, see [ARCHITECTURE.md](ARCHITECTURE.md).

## Features

- **Scrollable Interface**:
  - Vertical scrollbar for navigating long content when window is smaller than content
  - Works with both mouse wheel and scrollbar interaction
  - Dynamically adjusts scroll region when content changes (e.g., adding optional columns)
- **Global Metadata Configuration**: 
  - Application selector with "WGS Native" as default
  - Toggleable destinationTag, baseline_version, and CR0ID fields
  - Generate MD5 checksum option (adds output_signature to sample sheet)
  - Enable UGSB5 mode checkbox (adds `Max=TRUE` in [Global] when enabled)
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
- **SampleDB Registration**:
  - Register the current sample sheet with SampleDB directly from the File menu or the "Register to SampleDB" button
  - Pre-filled SMDB base URL and UMA email, editable library pool name, and an optional library tube barcode
  - With a tube barcode the sheet is registered as a library pool; leaving it blank uploads the CSV as a "New" sample sheet (registered once a tube barcode is added in SampleDB)
  - Suggested library pool name built from the CR0ID plus a compacted library-name range (e.g. `CR0-679_L1250-L1255`) — also used as the suggested CSV export filename
  - Duplicate library-pool name pre-check before registering
  - **Boost** toggle in the [Global] section selects the Boost vs non-Boost application mapping (requires SMDB application data)
  - Password is remembered for the app session after a successful registration (kept in memory only, never written to disk)
  - Requires SMDB application data (download applications from SMDB before registering)
- **Sample Sheet Viewer** (new tab):
  - Browse sample sheets (library pools) already registered in SampleDB without leaving the app
  - Switch between the **Sample Sheet Generator** and **Sample Sheet Viewer** tabs via the tab strip or the **View** menu
  - Inline connection bar reuses the saved SMDB base URL and UMA email — only a password is needed to connect
  - Lists registered pools (pool name + application) with server-side pagination
  - Search by pool name and filter by Sequenced / Analyzed status
  - **Look up “New” (uploaded) sheets** by library pool ID — SampleDB has no list endpoint for unregistered sheets, so you fetch them individually by ID (via the parse endpoint) to view their samples or copy them to the generator
  - **Register a “New” sheet** by adding a barcode (library tube, sample plate, or sample tube) in the Pool Details panel and clicking **Register**
  - Selecting a pool shows its samples (Sample ID@Library, index ID, index sequence, application type)
  - Pool detail also shows the CR0-ID, destinationTag, active modifiers (UGSB5/Max and Boost), preamp workflow (Free/Flex), and the sequencing/analysis recipes (resolved from the loaded SMDB application data)
  - **Edit and save** selected fields back to SampleDB — Destination Tag, Library Tube Barcode, Sample Plate Barcode, and Sample Tube Barcode(s) — via a **Save Changes** button (the Library Pool ID and CR0-ID are read-only, since the pool name cannot be changed after registration)
  - **Copy to Generator**: load a pool's `[Global]` settings (application, baseline version, destinationTag, CR0-ID, Max) and samples into the Sample Sheet Generator tab to quickly build a similar sheet
  - All network calls run on background threads so the UI stays responsive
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
    │   ├── samplesheet_registration_service.py  # SampleDB registration & upload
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
  - Check "Enable UGSB5 mode" to include `Max=TRUE` in the exported [Global] section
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

See [CHANGELOG.md](CHANGELOG.md) for complete version history.

**Current Version: 1.7.3** — Sample Sheet Viewer: look up “New” (uploaded) sheets by library pool ID, register them by adding a barcode, edit/save pool fields, and copy a pool into the generator
- Duplicate detection
- Optional column support

