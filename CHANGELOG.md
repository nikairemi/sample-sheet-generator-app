# Changelog

All notable changes to the Ultima UG100 Sample Sheet Generator will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.7.3] - 2026-06-12

### Added
- **Look up "New" (uploaded) sample sheets in the Viewer**: a new **Register New Sheet — Library Pool ID** field lets you fetch an uploaded-but-not-yet-registered sample sheet by its library pool ID (filename) and view its samples in the detail pane
  - Uses `GET /api/v2/sample-sheets/{name}/parse`; a trailing file extension (e.g. `.csv`) is tolerated
  - The parsed sheet can be **copied to the generator** like a registered pool
- **Register a "New" sheet from the Viewer**: when viewing an uploaded sheet, adding any barcode (library tube, sample plate, or sample tube) in the Pool Details panel enables a **Register** button that registers it as a real library pool via `POST /api/v3/lib-pools`; after registering, the pane reloads the now-registered pool and the button reverts to **Save Changes**
- **New service functions in `library_pool_service`**:
  - `parse_sample_sheet(base_url, token, sheet_name)` — returns the parsed sample sheet as a library pool dict
  - `register_library_pool(base_url, token, pool)` — registers a parsed sheet as a library pool (POST)

### Notes
- SampleDB exposes **no endpoint to *list*** uploaded ("New") sample sheets — they only appear in the registered-pool list (`/api/v3/lib-pools`) once a barcode is added. The viewer therefore looks them up individually by library pool ID.

### Changed
- **Documentation updates**: README, SDD, and changelog updated to cover the New-sheet lookup and registration
- **Version alignment**: Unified application/package version metadata to `1.7.3` across constants, package init, and setup metadata

## [1.7.2] - 2026-06-12

### Added
- **Copy to Generator from the Sample Sheet Viewer**: a new **Copy to Generator** button in the Pool Details panel loads the selected pool's data into the **Sample Sheet Generator** tab, so you can quickly build a similar sample sheet
  - Copies the `[Global]` settings — **application**, **baseline version**, **destinationTag**, **CR0-ID**, and the **Max** modifier
  - Copies the samples — each pool sample `name` (`<Sample_ID>@<Library_name>`) is split into **Sample_ID** / **Library_name**, with the index barcode number/sequence and application type
  - Missing barcode sequences and application types are autofilled on load; any optional columns referenced by the samples (e.g. `application_type`) are added automatically
  - Prompts for confirmation before replacing samples already in the generator, then switches to the generator tab
  - Pool-specific identifiers (library tube / sample plate / sample tube barcodes and recipes) are intentionally **not** copied

### Changed
- **`panels/samples_section.py`**: new public `load_samples(samples)` method that replaces the current samples programmatically (used by Copy to Generator)
- **Documentation updates**: README, SDD, and changelog updated to cover Copy to Generator
- **Version alignment**: Unified application/package version metadata to `1.7.2` across constants, package init, and setup metadata

## [1.7.1] - 2026-06-12

### Added
- **Editable pool details in the Sample Sheet Viewer**: the detail pane now lets you edit and save selected fields of a registered library pool back to SampleDB
  - Editable fields: **Destination Tag**, **Library Tube Barcode**, **Sample Plate Barcode**, and **Sample Tube Barcode(s)** (comma-separated for multiple)
  - A **Save Changes** button persists edits via `PUT /api/v3/lib-pools`, sending back the full pool object with only the edited fields mutated
  - **Library Pool ID** (formerly labeled "SQM ID") and **CR0-ID** are shown read-only — the SampleDB library pool name cannot be changed after registration, and the CR0-ID is derived from it
- **New service function `library_pool_service.update_library_pool(base_url, token, pool)`**: updates an existing library pool via `PUT /api/v3/lib-pools`; returns `(success, error)`

### Changed
- **Viewer layout**: moved the **Pool Details** panel to the bottom-left, directly under the **Registered Sample Sheets** list; the right pane now shows only the Samples table
- **Documentation updates**: README, SDD, and changelog updated to cover editable pool details and the update service
- **Version alignment**: Unified application/package version metadata to `1.7.1` across constants, package init, and setup metadata

## [1.7.0] - 2026-06-12

### Added
- **Sample Sheet Viewer**: New tab for browsing sample sheets (library pools) already registered in SampleDB
  - The app is now organized into two tabs — **Sample Sheet Generator** (the existing UI) and **Sample Sheet Viewer** — switchable from the tab strip or the new **View** menu
  - Inline connection bar that reuses the SMDB base URL and UMA email from settings; only a password is needed to connect (cached in memory for the session, never written to disk)
  - Lists registered library pools (pool name + application) with server-side pagination
  - Search by pool name and filter by **Sequenced** / **Analyzed** status
  - Selecting a pool loads its full detail and shows the samples (`name`, `indexId`, `indexSequence`, `application_type`)
  - Pool detail also shows the **CR0-ID**, **destinationTag**, active **modifiers** (UGSB5/Max and Boost), the preamp **workflow** (Free/Flex), and the **sequencing**/**analysis recipes** (recipe and workflow resolved from the loaded SMDB application data by application + version)
  - All network calls run on background threads so the UI stays responsive
- **New service `services/library_pool_service.py`**: read-only SampleDB access via `GET /api/v3/lib-pools`
  - `fetch_library_pools(...)` — paginated, filterable list of registered pools
  - `fetch_pool_detail(...)` — full detail (including samples) for a single pool via `full=true`
  - `fetch_library_pools_with_login(...)` — convenience wrapper that authenticates then fetches the first page
  - Reuses the existing UMA authentication flow from `samplesheet_registration_service`

### Changed
- **Tabbed layout**: `app.py` now hosts a `ttk.Notebook`; the generator's scrollable canvas lives in its own tab and mousewheel scrolling is scoped to the active tab
- **Documentation updates**: README, SDD, and changelog updated to cover the Sample Sheet Viewer
- **Version alignment**: Unified application/package version metadata to `1.7.0` across constants, package init, and setup metadata

## [1.6.1] - 2026-06-11

### Added
- **Workflow indicator**: The application description (next to the application dropdown in the [Global] section) now shows whether the selected application uses the **free** or **flex** preamp workflow
  - Sourced from the `Param - Preamp - Workflow` column of the SMDB application data and resolved per baseline version when one is selected
  - Only displayed when SMDB applications are loaded (the baseline CSV does not carry this field)

### Changed
- **Internal cleanup**: Removed the unused `get_active_barcodes` helper from `barcode_loader` and dropped the obsolete `services/smdb_downloader.py` copy (the package-level `smdb_downloader` module is the single source)
- **Version alignment**: Unified application/package version metadata to `1.6.1` across constants, package init, and setup metadata

## [1.6.0] - 2026-06-11

### Added
- **SampleDB registration**: Register the current sample sheet with SampleDB directly from the app
  - New "Register to SampleDB..." action in the File menu and a "Register to SampleDB" button next to Export
  - Register dialog with pre-filled SMDB base URL and UMA email, an editable library pool name, and an optional library tube barcode
  - **Tube barcode present** → creates a registered library pool (`POST /api/v3/lib-pools`)
  - **Tube barcode blank** → uploads the generated CSV as a "New" sample sheet (`POST /api/v2/sample-sheets/upload`), which becomes registered once a tube barcode is added in SampleDB
  - Duplicate library-pool name pre-check before registering
  - UMA authentication via `https://uma.app.ultimagen.com/api/auth/signin`
- **Boost global toggle**: New "Boost" checkbox in the [Global] section (default off)
  - Selects the Boost vs non-Boost `applicationMappingId` when registering
  - SMDB download now stores both the standard `ID` and the `Boost ID` per application/version
- **Library pool naming**: Suggested pool name built from the CR0ID (when present) plus a compacted library-name range (e.g. `CR0-679_L1250-L1255`)
  - The same name is now used as the suggested filename when exporting a sample sheet to CSV
- **Session password caching**: After a successful registration, the SampleDB password is remembered for the rest of the app session (kept in memory only — never written to disk)

### Changed
- **SMDB application data** now exposes the `applicationMappingId` (and Boost ID) needed for registration
- **Documentation updates**: README, SDD, and architecture notes updated to cover the SampleDB registration flow
- **Version alignment**: Unified application/package version metadata to `1.6.0` across constants, package init, and setup metadata

> **Note:** After upgrading, re-download `applications.csv` from SMDB so the new `Boost ID` column and corrected mapping IDs are available.

## [1.5.3] - 2026-03-20

### Added
- **UGSB5 mode global toggle**: New checkbox in [Global] section labeled "Enable UGSB5 mode"
  - When enabled, export now includes `Max=TRUE` in the [Global] section
  - When disabled, `Max` is omitted from export
  - Import and settings persistence support included for the `Max` flag
- **Architecture documentation**: Added `ARCHITECTURE.md` with an AI-agent-focused codebase map and change navigation guide

### Changed
- **Documentation updates**: README now documents the UGSB5 mode checkbox and links to architecture guidance
- **Version alignment**: Unified application/package version metadata to `1.5.3` across constants, package init, and setup metadata

## [1.5.1] - 2026-02-20

### Added
- Vertical scrollbar to main GUI window for improved navigation on smaller screens
- Scrollable canvas wrapper around all main sections (Global, Column Management, Samples)
- Dynamic scroll region that automatically adjusts when content changes
- **Resizable samples table**: Drag the resize grip below the samples treeview to expand/collapse the table vertically
- Mousewheel support for scrolling (works with scrollbar interaction)
- Settings persistence now saves before app restart via menu
- Samples table height is persisted across app restarts

### Fixed
- Settings now properly persist when using "Restart App" from Help menu
- Canvas scroll region now updates correctly when loading saved settings
- Optional columns now display immediately on app launch (no interaction needed)
- Improved UI refresh mechanism for better widget rendering after settings load

### Changed
- Cleaned up code with comprehensive inline comments
- Improved error handling for platform-specific operations (config folder opening)
- Simplified mousewheel binding implementation for better cross-platform compatibility

## [1.5.0] - 2026-02-20

### Changed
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

## [1.4.2] - 2026-02-19

### Fixed
- **Baseline Version Application Type Update**: Fixed issue where changing baseline version in SMDB mode did not dynamically update the application_type field in the samples input area
  - Added version-specific application type storage: `application_version_types` dictionary maps (app_name, version) → application_type
  - GlobalSection now has `get_baseline_version()` method
  - SamplesSection.update_application_type() now accepts optional version parameter and checks version-specific types first
  - Application type now updates immediately when users change baseline version
- **SMDB v1.9.0.0 Sequencing Recipe**: Applications with version 1.9.0.0 now display the actual value from the "Param - Seq - V - Recipe" column when "Param - Seq - V - Customrecipe" is blank
  - DataManager now checks both Customrecipe and Recipe columns for sequencing recipe values
  - Version 1.9.0.0 applications display the Recipe field value instead of showing nothing

## [1.4.1] - 2026-02-19

### Added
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

### Changed
- **Enhanced Clipboard/Import Logic**:
  - `parse_clipboard()` now accepts `barcodes_internal` dictionary for dual-format support
  - Import logic normalizes all barcode numbers before sequence auto-fill
  - Bidirectional barcode conversion with comprehensive validation
- **Documentation Updates**:
  - QUICKSTART.md expanded with numeric barcode conversion examples
  - Enhanced internal barcode mode section with practical workflows
  - Added new section on automatic barcode format normalization

## [1.4.0] - 2026-02-19

### Added
- **Internal Barcode Mode**: New Edit menu toggle to switch between external (Z####) and internal (UG-###) barcode identifiers
  - Feature only available when `internalbarcodes.csv` is present in the config folder
  - Bidirectional conversion with smart validation — samples with no Z equivalent are preserved during conversion
  - All dropdown menus (input row and inline editor) instantly reflect the current barcode mode
  - Conversion warning popup lists any samples that cannot be converted due to missing equivalents
  - Mode state is persisted in settings and restored on app launch
- **Window positioning**: Application window now reliably opens on top of other windows on macOS using platform-specific activation
- **Debug logging**: Enhanced logging for internal barcode mode toggle and conversion operations

## [1.3.6] - 2026-02-18

### Fixed
- **Autocomplete popup focus fix**: Fixed macOS issue where UI froze after selecting from the barcode autocomplete dropdown — now properly returns focus to the main window
- **Barcode validation**: Added double-check when adding samples to ensure Index_Barcode_Num matches Index_Barcode_Sequence from the lookup table, auto-correcting if out of sync
- **Inline editor robustness**: Barcode selection in inline editor now correctly auto-fills sequence even when typed directly without dropdown selection

## [1.3.5] - 2026-02-18

### Added
- **[Header] section in exports**: All exported sample sheets now include a [Header] section with Author (system username), Build Version, and Date (format: field in column 1, value in column 2)
- **Help menu improvements**: Help menu now offers "Instructions" (user-friendly step-by-step guide), "ReadMe File" (full technical documentation), and "Restart App" (recovery option for freezes with confirmation dialog)
- **Custom instructions**: New in-app Instructions guide written in plain language for beginners

### Fixed
- **Import robustness**: Non-ASCII character handling improved — file read with latin-1 fallback, characters removed, and user notified of field count affected
- **Export robustness**: [Samples] section enforces ASCII-only characters; all exported data sanitized before writing

### Changed
- **UI enhancements**: 
  - Global section description text increased to font size 12 for better readability
  - Treeview row height slightly increased (24px) for improved appearance

## [1.3.4] - 2026-02-17

### Changed
- **Lowpass Twist Expansion Improved**: Sample sheet expansion for lowpass_twist_v2 now triggers automatically if the selected application in the Global section has lowpass_twist_v2 as its default application_type, even if the optional column is not present

### Fixed
- **Clipboard Compatibility**: Paste feature now works reliably with Python 3.13 and newer, using a robust clipboard access method
- **Bug Fixes & UI Improvements**: Undo/Redo and Paste menu actions are fully functional regardless of button visibility

## [1.3.3] - 2026-02-17

### Changed
- **UI cleanup**: Removed Import UG Sample Sheet, Paste Samples, and Manage Config Files buttons from the GUI for a cleaner interface

### Fixed
- **Mac multi-monitor fix**: Dialogs (e.g., Download Applications from SMDB) now open centered relative to the main window, not the primary screen, preventing off-screen issues and window-following bugs on macOS

## [1.3.2] - 2026-02-17

### Added
- **Centralised constants** (`constants.py`): All column names, checkbox glyphs, default values, and limits extracted into a single module — eliminates magic-string typos across the codebase
- **Application-wide logging**: `logging` module wired into `app.py`, `data_manager.py`, `settings_service.py`, and `io_service.py`; replace all `print()` debug statements
- **Menu bar**: File (Import CSV, Export, Open Config, Exit), Edit (Undo Ctrl+Z, Redo Ctrl+Y, Paste Ctrl+V), and Help (About) menus added to the main window
- **Undo stack cap**: Undo/redo history capped at 50 entries using `collections.deque(maxlen=50)` to prevent unbounded memory growth
- **Import column validation**: CSV import now warns when required columns (`Sample_ID`, `Library_name`, `Index_Barcode_Num`, `Index_Barcode_Sequence`) are missing, logging the issue rather than silently failing
- **Type hints**: Full `typing` annotations added to all functions in `sample_service.py` and `io_service.py`
- **Unit tests** (`tests/test_services.py`): New test suite covering `validate_sample_id`, `build_sample_data`, `find_duplicates`, and `parse_clipboard`

### Changed
- **Error handling improvements** in `settings_service.py`: Specific exception types (`json.JSONDecodeError`, `PermissionError`, `OSError`) replace bare `except` blocks; validates loaded data is a dict before use
- **Constants wired across all panels**: `inline_edit.py`, `samples_section.py`, and `global_section.py` now import and use constants throughout — no more raw column-name strings in UI code

## [1.3.1.1] - 2026-02-17

### Changed
- **Bold description labels**: SMDB application description labels (Sequencing Recipe, Analysis Recipe, Barcode Schema) are now rendered in bold for better readability

## [1.3.1] - 2026-02-17

### Added
- **Duplicate error notice**: Red status text at the bottom of the GUI displays which Sample IDs and Barcodes are duplicated — no more guessing from row highlights alone
- **Sample counter**: Dynamic "Samples: N" counter in the status bar shows the current number of samples in the table
- **Undo / Redo (Ctrl+Z / Ctrl+Y)**: Full undo and redo support for inline cell edits, sample additions, pastes, imports, and row removals — replaces the old undo button with standard keyboard shortcuts
- **SMDB application descriptions**: When using SMDB applications, the description label shows Sequencing Recipe, Analysis Recipe, and Barcode Schema sourced from SMDB fields
- **Version-aware descriptions**: Selecting a different baseline version updates the application description to reflect that version's specific recipe and barcode schema attributes

## [1.3.0] - 2026-02-17

### Changed
- **Modular architecture**: Refactored monolithic `app.py` (~2,100 lines) into a clean multi-module structure with `widgets/`, `panels/`, and `services/` subpackages — `app.py` is now a slim ~200-line compositor
- **Read-only barcode sequence**: The Index_Barcode_Sequence field is now read-only — it auto-fills from the selected barcode and cannot be manually edited (input row or inline editor)

### Fixed
- **BOM-safe CSV import**: Importing Excel-exported CSV files with a UTF-8 BOM no longer silently skips the [Global] section
- **Import column sync fix**: Custom optional columns found during CSV import now immediately appear in the Active Columns display (previously required toggling a column to refresh)

### Added
- **Comprehensive code documentation**: Added clear docstrings and inline comments across all modules

## [1.2.1] - 2026-02-17

### Added
- **Checkbox-based sample selection**: Replaced Ctrl+Click/Shift+Click multi-select with a dedicated checkbox column (☐/☑) for easier row selection
- **Select All / Deselect All buttons**: Quickly check or uncheck all samples in the table
- **Searchable dropdowns**: All dropdown fields now support typing to filter options with a custom autocomplete popup that doesn't steal focus

### Changed
- **Improved inline editing stability**: Inline editors now dismiss via click-outside detection instead of unreliable FocusOut events
- **Unicode sanitization**: Corrupted characters (U+FFFD) from SMDB-sourced CSV data are automatically cleaned at load time

## [1.2.0] - 2026-02-17

### Added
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

## [1.1.1] - 2026-02-17

### Added
- **Generate MD5 checksum**: New checkbox in [Global] section — when enabled, adds `output_signature: enable` column to exported sample sheet
- **Import support for output_signature**: Importing a sample sheet with `output_signature: enable` auto-checks the MD5 checkbox
- **Cross-platform build**: `build_exe.py` now supports macOS (.app bundle) in addition to Windows (.exe)
- **Project reorganization**: Tests moved to `tests/`, build scripts moved to `scripts/` for a cleaner root folder

### Changed
- **Improved description layout**: All field descriptions are now right-aligned at a consistent vertical line for a cleaner look
- **Persistent descriptions**: Descriptive help text remains visible even when fields are toggled off

### Fixed
- **Multi-select double-click fix**: Selecting multiple rows and double-clicking an optional column no longer deselects everything

## [1.1.0] - 2026-02-17

### Added
- **Inline cell editing**: Double-click any cell in the samples table to edit directly — no more popup dialogs
- **Multi-select bulk editing**: Select multiple rows and change optional column values for all at once
- **Toggleable fields**: destinationTag, baseline_version, and CR0ID can be toggled on/off with checkboxes
- **Descriptive help text**: Inline descriptions appear next to baseline_version and CR0ID fields
- **Settings persistence**: Toggle states, field values, and optional columns are saved and restored between sessions
- **Default application**: App starts with "WGS Native" pre-selected
- **Application moved to top**: Application field is now the first row in the [Global] section
- **Smart field retention**: application_type and barcode values persist between sample entries
- **Order-independent CSV import**: [Global] and [Samples] sections can appear in any order

### Changed
- **Import button renamed**: "Import from CSV" → "Import from UG Sample Sheet"

## [1.0.1] - 2026-02-16

### Added
- Enhanced CSV import to support UG100 sample sheet format with [Global] and [Samples] sections
- Auto-populate Global section fields (application, destinationTag, CR0ID) from imported CSV
- Auto-detect and create optional columns from imported CSV files
- Improved error reporting for CSV import failures

## [1.0.0] - 2026-02-15

### Added
- Initial release with proper package structure
- Full GUI application for UG100 sample sheet generation
- Configurable via CSV files
- Import/export functionality
