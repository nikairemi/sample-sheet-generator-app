# Quick Start Guide

## For Non-Technical Users (Easiest)

**Just want to run the app? Double-click one of these files:**

- **Windows**: `Start Sample Sheet Generator.bat`
- **Any OS with Python**: `run.py`

No installation needed! (Python must be installed on your computer)

No installation needed! (Python must be installed on your computer)

---

## For Developers

### Installation

1. **Open a terminal in this directory**

2. **Install the package**:
   ```bash
   pip install -e .
   ```
   The `-e` flag installs in "editable" mode, so changes to the code take effect immediately.

3. **Run the application**:
   ```bash
   ssgen
   ```
   Or:
   ```bash
   python -m sample_sheet_generator
   ```

## Without Installation

If you prefer not to install:

```bash
python -m sample_sheet_generator
```

## Creating a Standalone Executable (.exe)

**Easy way** - Just run this script:

```bash
python build_exe.py
```

This will:
- Install PyInstaller if needed
- Build a standalone executable with all dependencies
- Create a "Sample Sheet Generator" folder with the .exe inside
- Clean up temporary build files

The "Sample Sheet Generator" folder contains:
- `Sample Sheet Generator/Sample Sheet Generator.exe` - The main executable
- `_internal/` - Dependencies folder (must stay with the .exe)

This folder can be copied to any Windows computer and run **without Python installed**!

**Manual way** (advanced):

```bash
pip install pyinstaller
pyinstaller --onedir --windowed --name "Sample Sheet Generator" --add-data "sample_sheet_generator;sample_sheet_generator" run.py
# Output will be in dist/ folder
```

## Troubleshooting

### tkinter not found (Linux only)
```bash
sudo apt-get install python3-tk
```

### Package not found
Make sure you're in the `sample-sheet-generator-app` directory when running `pip install -e .`

### Import errors
Try uninstalling and reinstalling:
```bash
pip uninstall sample-sheet-generator
pip install -e .
```
