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

## Sample Sheet Viewer (v1.7.0+)

Browse and edit sample sheets already in SampleDB without leaving the app.

1. Switch to the **Sample Sheet Viewer** tab (tab strip or the **View** menu)
2. Enter your password in the connection bar (the SMDB URL and UMA email are reused) and click **Connect**
3. The registered library pools load with pagination — **search** by pool name and filter by **Sequenced** / **Analyzed**
4. Select a pool to see its samples and details (CR0-ID, destination tag, modifiers, workflow, recipes)
5. **Edit** the Destination Tag or barcode fields and click **Save Changes** to update the pool
6. **Copy to Generator** loads the pool's global settings and samples into the generator tab to build a similar sheet

### Viewing & registering "New" (uploaded) sheets
- SampleDB has no endpoint to *list* uploaded sheets, so enter the exact **Library Pool ID** (the CSV filename) in the **Register New Sheet** field and click **Look Up**
- Once it loads, add a barcode (library tube, sample plate, or sample tube) in the Pool Details panel and click **Register** to turn it into a registered library pool

## Internal Barcode Mode (v1.4.0+)

> **Note:** This feature is only available if `internalbarcodes.csv` exists in the `config/` folder.

Internal Barcode Mode allows you to toggle between **external barcodes** (Z####) and **internal barcodes** (UG-###) identifiers. This is useful when you need to work with alternative barcode formats while maintaining bidirectional conversion.

### How to Use

1. **Launch the application**
2. In the **Edit** menu, you'll see **"Internal Barcode Mode"** (if available)
3. **Check the box** to switch to internal barcode mode:
   - Sample barcodes will automatically convert from Z#### to UG-###
   - All barcode dropdowns will show UG-### options
   - Sequences will be looked up from the internal barcode database
4. **Uncheck the box** to switch back to external barcode mode:
   - Sample barcodes will convert back to Z#### format
   - All barcode dropdowns will show Z#### options again
   - A warning will appear if any samples cannot be converted (e.g., UG-7 has no Z equivalent)

### Features

- **Automatic conversion**: Bidirectional conversion between Z#### and UG-### barcodes
- **Dropdown synchronization**: Both input row and inline editor dropdowns show the correct barcode set
- **State persistence**: Your mode preference is saved and restored when you restart the app
- **Sequence lookup**: Correct sequences are shown based on the active barcode format
- **Unconvertible sample handling**: Samples without Z equivalents will remain unconverted with a warning popup

### Example Workflow

```
1. Add 3 samples with Z barcode numbers (Z0008, Z0113, Z0150)
2. Click Edit → Check "Internal Barcode Mode"
3. Samples automatically convert: Z0008→UG-1, Z0113→UG-2, Z0150→UG-3
4. Barcode dropdowns now show UG-### options
5. Export sample sheet with internal barcode IDs
6. Uncheck "Internal Barcode Mode"
7. Barcode numbers convert back to Z0008, Z0113, Z0150
```

### Troubleshooting

**Menu item is disabled or missing:**
- Ensure `config/internalbarcodes.csv` exists in the application folder
- The file should contain columns: `ug_id`, `z_id`, and `sequence`

**"Unconvertible Samples" warning:**
- Some UG IDs don't have Z equivalents (e.g., UG-7)
- These samples will keep their original barcode ID with a warning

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

## What's New

### v1.7.0 – v1.7.3
- **Sample Sheet Viewer** tab: browse registered library pools (paginated/searchable) and view their samples and attributes
- **Edit & save** a pool's Destination Tag and barcode fields back to SampleDB
- **Copy to Generator**: load a pool's global settings and samples into the generator tab
- **Look up & register "New" sheets**: fetch an uploaded sheet by its Library Pool ID, then register it by adding a barcode

### v1.4.0
- **Internal Barcode Mode**: Toggle between external (Z####) and internal (UG-###) barcode identifiers
  - Automatic bidirectional conversion between Z and UG barcode formats
  - Synchronized dropdown updates for both input row and inline editor
  - State persistence between sessions
  - Warning popup for unconvertible samples
  - Requires `internalbarcodes.csv` in the config/ folder

### v1.3.4
- Sample sheet expansion for lowpass_twist_v2 now triggers automatically if the selected application in the Global section has lowpass_twist_v2 as its default application_type, even if the optional column is not present.
- Paste feature is compatible with Python 3.13 and newer.
