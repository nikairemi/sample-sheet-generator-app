# Quick Start Guide

> **Note on `python` vs `python3`:** On **Windows**, the command is typically `python` and `pip`. On **macOS/Linux**, use `python3` and `pip3`. The examples below show both.

## For Non-Technical Users (Easiest)

**Just want to run the app? Double-click one of these files:**

- **Windows**: `scripts\Start Sample Sheet Generator.bat`
- **Any OS with Python**: `run.py`

No installation needed! (Python must be installed on your computer)

> **Note:** The SMDB download feature requires the `requests` package. If you see an import error when clicking "Download Applications from SMDB", run:
> ```bash
> pip install requests     # Windows
> pip3 install requests    # macOS / Linux
> ```

---

## For Developers

### Installation

1. **Open a terminal in this directory** (the repository root containing `run.py`)

2. **Install the package**:
   ```bash
   pip install -e .       # Windows
   pip3 install -e .      # macOS / Linux
   ```
   The `-e` flag installs in "editable" mode, so changes to the code take effect immediately.

3. **Run the application**:
   ```bash
   ssgen
   ```
   Or:
   ```bash
   python -m sample_sheet_generator    # Windows
   python3 -m sample_sheet_generator   # macOS / Linux
   ```

## Without Installation

> **Important:** You must run from the **repository root** folder (the one containing `run.py`), not from inside `sample_sheet_generator/`.

```bash
pip install requests       # Windows (one-time)
pip3 install requests      # macOS / Linux (one-time)

python -m sample_sheet_generator    # Windows
python3 -m sample_sheet_generator   # macOS / Linux
```

## Using SMDB Applications

1. In the **[Global]** section, click **"Download Applications from SMDB"**
2. Enter the SMDB base URL, your UMA email, and password
3. Wait for the download to complete — progress is shown in the dialog
4. Check **"Use SMDB Applications"** to switch to the downloaded data
5. The application dropdown and baseline version dropdown will update automatically
6. The SMDB base URL is remembered for next time

## Creating a Standalone Executable (.exe)

**Easy way** - Just run this script:

```bash
python3 scripts/build_exe.py    # macOS / Linux
python scripts/build_exe.py     # Windows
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
pip install pyinstaller       # Windows
pip3 install pyinstaller      # macOS / Linux

pyinstaller --onedir --windowed --name "Sample Sheet Generator" --add-data "sample_sheet_generator;sample_sheet_generator" run.py
# Output will be in dist/ folder
```

## Troubleshooting

### tkinter not found (Linux only)
```bash
sudo apt-get install python3-tk
```

### Package not found
Make sure you're in the `sample-sheet-generator-app` directory when running `pip install -e .` (or `pip3` on macOS/Linux).

### Import errors
Try uninstalling and reinstalling:
```bash
pip uninstall sample-sheet-generator    # Windows
pip3 uninstall sample-sheet-generator   # macOS / Linux

pip install -e .       # Windows
pip3 install -e .      # macOS / Linux
```

---

## What's New in v1.3.4

- Sample sheet expansion for lowpass_twist_v2 now triggers automatically if the selected application in the Global section has lowpass_twist_v2 as its default application_type, even if the optional column is not present.
- Paste feature is compatible with Python 3.13 and newer.
