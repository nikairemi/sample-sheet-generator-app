# Ultima UG100 Sample Sheet Generator

A robust, production-ready GUI application for generating sample sheets for sequencing on the Ultima UG100 platform.

## Features

- **Global Metadata Configuration**: Set destinationTag, application, baseline_version, and CR0ID
- **Sample Management**: Add, edit, and remove samples in a tabular format
- **Barcode Management**: Auto-fill barcode sequences from a configurable database
- **Duplicate Detection**: Automatically highlights duplicate Sample IDs and barcodes in real-time
- **Optional Columns**: Add custom columns like application_type and sample_by_barcode
- **Smart Auto-Population**: 
  - Application types automatically populate based on selected application
  - Pasted/imported samples inherit application_type from Global settings
  - New samples auto-populate application_type when column is active
- **Import/Export**: 
  - Import samples from CSV files (supports both flat CSV and structured [Global]/[Samples] format)
  - Auto-detects and populates Global section fields from imported CSV
  - Auto-creates optional columns found in imported CSV
  - Paste multiple samples from clipboard (Excel/spreadsheet compatible)
  - Export complete sample sheets in proper UG100 format
- **Configurable**: Manage applications, destinations, and barcodes via CSV files
- **Robust Path Handling**: Config folder is always found relative to package installation
- **Professional Package Structure**: Proper Python package with installable setup

## Requirements

- Python 3.6 or higher
- tkinter (usually included with Python)
  - Windows/macOS: Included by default
  - Linux: May need to install separately: `sudo apt-get install python3-tk`

## Installation

### Option 1: Install as a Package (Recommended)

```bash
# Clone or download this repository
cd sample-sheet-generator-app

# Install in development mode (editable)
pip install -e .

# Or install as a regular package
pip install .
```

After installation, you can run the application from anywhere:

```bash
# Run via command line entry point
ssgen

# Or run as a Python module
python -m sample_sheet_generator
```

### Option 2: Run Directly Without Installation

```bash
cd sample-sheet-generator-app
python -m sample_sheet_generator
```

## Package Structure

```
sample-sheet-generator-app/
├── README.md                         # This file
├── LICENSE                           # License file
├── setup.py                          # Installation script
├── requirements.txt                  # Dependencies (minimal)
├── .gitignore                        # Git ignore patterns
│
└── sample_sheet_generator/          # Main package
    ├── __init__.py                  # Package initialization
    ├── __main__.py                  # Entry point for -m execution
    ├── app.py                       # GUI application class
    ├── data_manager.py              # Data management module
    │
    └── config/                      # Configuration files
        ├── applications.csv         # Application definitions
        ├── barcodes.csv             # Barcode sequences
        └── destinations.csv         # Destination options
```

## Usage

### Basic Workflow

1. **Configure Global Settings**: 
   - Select or enter destinationTag (where data will be sent)
   - Choose application from dropdown or enter custom
   - Optionally set baseline_version and CR0ID

2. **Add Samples**: 
   - Enter sample information manually, or
   - Import from CSV file (supports UG100 format with [Global] and [Samples] sections), or
   - Paste from Excel/spreadsheet (Ctrl+V)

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

- **applications.csv**: Define available applications with descriptions and types
- **barcodes.csv**: Barcode numbers and their sequences
- **destinations.csv**: Available output destinations

Click "Manage Config Files" in the application to open the config folder in your file explorer.

## Creating a Standalone Executable

To create a standalone .exe file (Windows) for users without Python:

### Easy Method (Recommended)

```bash
python build_exe.py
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
# Install development dependencies
pip install -e .[dev]

# Run tests
python -m pytest tests/
```

### Code Structure

- **`data_manager.py`**: Handles loading/saving configuration files (applications, barcodes, destinations)
- **`app.py`**: Main GUI application with tkinter
- **`__main__.py`**: Entry point that creates the tkinter window and starts the app
- **`__init__.py`**: Package metadata and exports

## License

MIT License - See LICENSE file for details

## Author

Nika Iremadze
Date: February 15, 2026

## Version History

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
