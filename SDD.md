# Software Design Document
## Ultima UG100 Sample Sheet Generator — v1.7.3

---

## 1. Overview

The **Ultima UG100 Sample Sheet Generator** (`ssgen`) is a desktop GUI application that produces structured CSV sample sheets for sequencing runs on the Ultima UG100 sequencing platform. It replaces manual spreadsheet assembly with a validated, form-driven workflow that enforces the UG100 CSV format and prevents common errors (bad IDs, duplicate barcodes, encoding issues).

The UI is organized into two tabs: a **Sample Sheet Generator** (the primary form-driven workflow) and a **Sample Sheet Viewer** for browsing — and editing selected fields of — sample sheets (library pools) already registered in SampleDB.

The application is distributed as a Python package (`sample_sheet_generator`) and can be launched via an installed CLI entry point (`ssgen`), as a module (`python -m sample_sheet_generator`), or directly via `run.py`.

---

## 2. System Context

```
┌──────────────────────────────────────────────────────┐
│    Operator (wet lab / bioinformatics)               │
└─────────────────────┬────────────────────────────────┘
                      │ GUI interaction
┌─────────────────────▼────────────────────────────────┐
│         Sample Sheet Generator App                   │
│              (Tkinter desktop GUI)                   │
│                                                      │
│  Reads from:  config/*.csv  (barcodes,               │
│               applications, destinations)            │
│  Writes to:   <user-chosen>.csv                      │
│  Persists to: config/settings.json                   │
└───────────────┬──────────────────────────────────────┘
                │ HTTPS (optional)
┌───────────────▼──────────────────────────────────────┐
│  UMA / SMDB Platform (Ultima internal API)           │
│  (application definitions with sequencing            │
│  recipes, analysis recipes, barcode schema)          │
└──────────────────────────────────────────────────────┘
```

**Inputs:**
- User form entries (application, destination, sample IDs, barcodes)
- CSV import (existing UG100 sample sheet for re-editing)
- Clipboard paste (rows from Excel/spreadsheets)
- Config CSVs (barcode tables, application lists, destination lists)
- SMDB API (optional live application data download)

**Output:** A `.csv` sample sheet in UG100 format with `[Header]`, `[Global]`, and `[Samples]` sections.

**SampleDB integration (HTTPS, optional):** Beyond downloading application definitions, the app can register sample sheets to SampleDB (`POST /api/v3/lib-pools`), read back registered library pools for the Viewer (`GET /api/v3/lib-pools`), and update selected fields of a pool from the Viewer (`PUT /api/v3/lib-pools`). UMA handles authentication on its own host (`uma.app.ultimagen.com`).

---

## 3. Architecture

The codebase follows a **thin-compositor** pattern: the central `app.py` wires together independent UI panels and delegates all logic to a services layer.

```
app.py (SampleSheetGenerator)
│
├── data_manager.py (DataManager) ──── config/*.csv loaders
├── smdb_downloader.py ──────────────── SMDB API client (application download)
│
├── panels/
│   ├── global_section.py    — [Global] metadata widgets
│   ├── samples_section.py   — [Samples] table + input row
│   ├── column_management.py — optional columns control
│   ├── viewer_section.py    — Sample Sheet Viewer tab (SampleDB browser + field editor)
│   └── inline_edit.py       — in-place cell editing
│
├── services/
│   ├── io_service.py                 — CSV export / import / clipboard
│   ├── sample_service.py             — validation & duplicate detection
│   ├── barcode_conversion_service.py — Z↔UG conversion
│   ├── application_loader.py         — application CSV loader
│   ├── barcode_loader.py             — barcode CSV loader
│   ├── settings_service.py           — JSON settings load/save
│   ├── undo_service.py               — UndoRedoStack
│   ├── expand_twist_lowpass.py       — lowpass_twist_v2 expansion
│   ├── samplesheet_registration_service.py — SampleDB library-pool registration
│   └── library_pool_service.py       — SampleDB library-pool browsing + updates
│
└── widgets/
    ├── autocomplete_combobox.py — filterable dropdown
    ├── toggle_field.py          — label+entry with on/off toggle
    └── dialogs.py               — SMDB download + SampleDB register dialogs
```

**Design rule:** Services contain no Tkinter imports. Panels contain no CSV or file I/O logic. `app.py` contains no business logic.

---

## 4. Module Descriptions

### 4.1 `app.py` — SampleSheetGenerator
The root compositor. Responsibilities:
- Creates the `DataManager` and all panels.
- Builds the menu bar (File, Edit, View, Help).
- Hosts a `ttk.Notebook` with two tabs: **Sample Sheet Generator** (Global/Columns/Samples panels in a scrollable canvas) and **Sample Sheet Viewer** (`viewer_section.py`). Mousewheel scrolling is bound/unbound on tab change so it only affects the generator canvas.
- Wires cross-panel callbacks (e.g., application change triggers `update_application_type` in `SamplesSection`).
- Orchestrates Export (`_export()`): collects `global_data`, `samples`, and `optional_columns`, then calls `io_service.export_sample_sheet()`.
- Orchestrates Import: delegates to `SamplesSection.import_samples_csv()`, which pushes `[Global]` values back to `GlobalSection` via the `on_global_import` callback.
- Handles internal barcode mode toggle (Edit menu): calls `barcode_conversion_service` and rebuilds the samples table.
- Saves/loads `settings.json` on open/close via `settings_service`.
- Implements Undo (Ctrl+Z) / Redo (Ctrl+Y) by delegating to an `UndoRedoStack` capped at 50 entries.

### 4.2 `data_manager.py` — DataManager
Facade over all config CSV data. On construction it loads:
- **Applications** (from `baseline_applications.csv` or `applications.csv` if SMDB data is present) — names, descriptions, types, versions.
- **Barcodes** (`barcodes.csv`) — `Z#### → sequence` mapping.
- **Internal barcodes** (`internalbarcodes.csv`, optional) — `UG-### → sequence` plus bidirectional `Z↔UG` maps.
- **Destinations** (`destinations.csv`) — destination tags and descriptions.

Exposes plain Python dicts and lists; no UI code.

### 4.3 `panels/global_section.py` — GlobalSection
Renders and manages the `[Global]` metadata fields:

| Field | Default | Notes |
|---|---|---|
| `application` | WGS Native | Dropdown + custom text entry |
| `destinationTag` | *(optional)* | ToggleField — can be hidden |
| `baseline_version` | *(optional)* | Plain text or versioned dropdown in SMDB mode |
| `CR0ID` | *(optional)* | ToggleField |
| `output_signature` / MD5 | unchecked | Checkbox — adds `output_signature=enable` |
| `Max` (UGSB5 mode) | unchecked | Checkbox — adds `Max=TRUE` |
| SMDB URL | persisted | Configures SMDB API base URL |

Key methods: `get_global_data()` (for export), `set_global_data()` (after import), `get_state()` / `set_state()` (for settings persistence).

### 4.4 `panels/samples_section.py` — SamplesSection
Owns the samples list and the sample input UI:
- **Input row**: `Sample_ID`, `Library_name`, `Index_Barcode_Num` (dropdown auto-fills sequence), `Index_Barcode_Sequence`.
- **Treeview table**: core columns + any optional columns; per-row checkbox; drag-resize.
- **Management buttons**: Add, Select All/None, Remove selected, Clear all, Import CSV, Paste from clipboard.
- **Inline editing**: `InlineEditManager` handles double-click cell edits with `UndoRedoStack` integration.
- **Multi-select bulk edit**: select multiple rows and edit optional columns simultaneously.
- **Duplicate detection**: real-time highlighting of duplicate `Sample_ID` or `Index_Barcode_Num`; red error banner.
- **Status bar**: live sample count.

Validation on add: `Sample_ID` and `Library_name` must match `^[a-zA-Z0-9_.-]+$`.

### 4.5 `panels/column_management.py` — ColumnManagementSection
UI for adding/removing optional columns (`application_type`, `sample_by_barcode`, and user-defined names). Changes trigger `SamplesSection.rebuild()` to redraw the Treeview.

### 4.5b `panels/viewer_section.py` — SampleSheetViewerSection
The **Sample Sheet Viewer** tab — a browser for library pools registered in SampleDB, with inline editing of selected fields. Self-contained `ttk.Frame` with no business logic beyond view orchestration:
- **Connection bar**: SMDB URL + UMA email (prefilled from the generator's shared settings via accessor callbacks) + password; a **Connect** button authenticates and loads the first page. Password is cached in app memory for the session only.
- **Toolbar**: search by pool name; Sequenced / Analyzed filters (Any/Yes/No); Search and Refresh. A second row (“Register New Sheet — Library Pool ID”) looks up an uploaded (“New”) sample sheet by its library pool ID via the parse endpoint (SampleDB has no endpoint to list unregistered sheets). Once displayed, adding a barcode in the Pool Details panel enables a **Register** button that registers the sheet as a library pool (POST).
- **Left pane**: a **Pool list** (`Treeview`: pool name + application) on top, and the **Pool Details** panel directly below it.
- **Pool Details** (bottom-left): pool attributes including **Library Pool ID** and **CR0-ID** (read-only — the pool name cannot be changed and the CR0-ID is derived from it), **modifiers** (UGSB5/Max and `applicationMultiplier`, e.g. Boost), preamp **workflow** (Free/Flex), and **sequencing**/**analysis recipes**. Editable `Entry` fields — **Destination Tag**, **Library Tube Barcode**, **Sample Plate Barcode**, and **Sample Tube Barcode(s)** (comma-separated) — are persisted by a **Save Changes** button. A **Copy to Generator** button loads the pool's `[Global]` data (application, baseline version, destinationTag, CR0-ID, Max) and samples into the generator tab (via the `on_copy_to_generator` callback) to build a similar sheet. Recipe and workflow values are resolved from the loaded SMDB application data (`DataManager`) by application + version; deprecated recipe-based pools expose recipe names directly on the pool and are preferred when present.
- **Right pane**: a `Treeview` of the selected pool's samples (`name`, `indexId`, `indexSequence`, `application_type`).
- **Pagination**: Prev/Next with a page indicator driven by the API's `total` and a fixed page size.

**Save flow:** the full pool fetched with `full=true` is kept in `_current_pool`; on save it is copied, the edited fields are mutated (`libraryTubeBarcode`, `samplePlateBarcode`, `sampleTubeBarcodes` split on commas, and `globalAttributes.destinationTag`), and sent via `library_pool_service.update_library_pool`. **Copy flow:** `_build_copy_payload` maps the pool into a `[Global]` dict and generator-keyed sample rows (splitting each sample `name` on `@` into `Sample_ID`/`Library_name`), passed to `app.py._copy_pool_to_generator`. All network calls run on background daemon threads; results are marshalled back to the Tk main thread via `self.after(...)`. Delegates all HTTP work to `services/library_pool_service.py`.

### 4.6 `services/io_service.py`
**Export** (`export_sample_sheet`):
1. Writes `[Header]` section: author (from OS username), date, app version.
2. Writes `[Global]` section: key row then value row.
3. Writes `[Samples]` section: header row then one row per sample.
4. Special case: `lowpass_twist_v2` application type triggers `expand_twist_lowpass.py`, which multiplies each sample × 12 TWiP1 sub-barcodes (adding `Index2_Barcode_Num` and `Index2_Barcode_Sequence` columns).

**Import** (`parse_import_csv`): Reads `[Global]` and `[Samples]` sections in any order. Returns `(global_data, samples, extra_columns)`. Unknown columns in `[Samples]` are returned as `extra_columns` so the app can auto-create them.

**Clipboard** (`parse_clipboard`): Parses tab-delimited text (copied from Excel). Normalizes bare integers to `UG-###` format if in internal barcode mode.

### 4.7 `services/barcode_conversion_service.py`
Pure functions:
- `convert_z_to_ug(samples, z_to_ug_map, ug_sequences)` — replaces all `Z####` IDs with `UG-###` equivalents.
- `convert_ug_to_z(samples, ug_to_z_map, z_sequences)` — reverse; returns a list of samples that could not be converted (no Z equivalent).
- `detect_internal_barcodes(samples)` — checks if any sample has a `UG-###` barcode.
- `count_internal_barcodes(samples)` — count of rows with `UG-###` IDs.

### 4.8 `services/undo_service.py` — UndoRedoStack
Generic stack backed by `collections.deque` with a configurable max depth (default: 50). Stores caller-defined dicts. Provides `push`, `pop_undo`, `pop_redo`, `push_redo`, `can_undo`, `can_redo`, and `clear`.

### 4.9 `services/settings_service.py`
Loads/saves `config/settings.json` using `json`. Returns empty dict on missing or corrupt file; never raises. Persisted keys include toggle states, optional column list, SMDB URL, barcode mode, and table height.

### 4.10 `smdb_downloader.py`
Authenticates to the UMA/SMDB REST API (JWT via sign-in endpoint), fetches all non-archived application configs, flattens nested parameter objects into columns, deduplicates by `(Application Name, Version)` preferring Boost variants, and writes `applications.csv` to the config directory. Logs warnings on partial failures; never silently swallows errors.

### 4.11 `services/expand_twist_lowpass.py`
Handles `lowpass_twist_v2` application type: expands each sample into 12 sub-rows, one per entry in the TWiP1 panel (predefined index2 barcode panel of 12 6-mer sequences). Adds `Index2_Barcode_Num` and `Index2_Barcode_Sequence` columns to the output.

### 4.12 `services/samplesheet_registration_service.py`
Registers the current sample sheet with SampleDB (closing the loop on the otherwise read-only SMDB integration). Pure service logic with no Tkinter imports. Functions:
- `authenticate(base_url, email, password)` — UMA sign-in (`POST https://uma.app.ultimagen.com/api/auth/signin`), returns `(token, error)`. UMA auth is on its own host, separate from the SMDB data host.
- `check_existing_pool(base_url, token, name)` — `GET /api/v3/lib-pools?libraryPool=` duplicate-name pre-check.
- `build_payload(name, application_mapping_id, max_flag, global_data, samples, library_tube_barcode=None)` — maps app data to the API `LibraryPool` schema. Sample `name` is `<Sample_ID>@<Library_name>`; recognized optional columns (`application_type`, `material`, `alignment`, `output_type`, `secondary_analysis`) map to `Sample` fields.
- `register_library_pool(...)` — authenticates, optionally guards against duplicate names, then `POST /api/v3/lib-pools` (the pool shows as **Registered**).
- `upload_sample_sheet(base_url, email, password, file_path, ...)` — authenticates then `POST /api/v2/sample-sheets/upload` (multipart). The sheet shows as **New** until a library tube barcode is added.
- `build_library_pool_name(global_data, samples)` / `compact_library_names(names)` — suggest a pool name from the CR0ID plus a compacted library-name range (e.g. `CR0-679_L1250-L1255`).

**Register vs upload:** `app.py._register_to_smdb()` chooses the endpoint by whether a tube barcode is entered — present → register a library pool; blank → generate the CSV and upload it as a New sample sheet.

**Boost:** Boost is a distinct application mapping ID (Boost vs non-Boost variant). The downloader stores both (`ID` and `Boost ID`); the **Boost** toggle in the Global section selects the Boost mapping when enabled (default off). Requires SMDB-mode applications so the `applicationMappingId` can be resolved. Invoked via `widgets/dialogs.SampleDBRegisterDialog`.

### 4.13 `services/library_pool_service.py`
Read-only access to library pools registered in SampleDB plus updates to existing pools, used by the Sample Sheet Viewer. Pure service logic with no Tkinter imports; authentication is delegated to `samplesheet_registration_service.authenticate` to avoid duplicating the UMA sign-in flow. Functions:
- `fetch_library_pools(base_url, token, *, page_number, page_size, library_pool, library_tube_barcode, is_seqed, is_analyzed)` — `GET /api/v3/lib-pools` with pagination and optional filters; returns `({'total', 'pools'}, error)`.
- `fetch_pool_detail(base_url, token, library_pool_name)` — `GET /api/v3/lib-pools?full=true&libraryPool=` for a single pool including its samples; returns `(pool, error)`.
- `parse_sample_sheet(base_url, token, sheet_name)` — `GET /api/v2/sample-sheets/{name}/parse` to fetch an uploaded (“New”) sample sheet by its library pool ID (extension tolerated) as a parsed library pool; returns `(pool, error)`. Used by the Viewer's New-sheet lookup. Note SampleDB has no endpoint to *list* uploaded sheets, so they can only be retrieved individually by ID.
- `register_library_pool(base_url, token, pool)` — `POST /api/v3/lib-pools` to register a parsed New sheet (with a barcode added) as a library pool; returns `(success, error)`.
- `fetch_library_pools_with_login(base_url, email, password, *, progress_callback, **kwargs)` — convenience wrapper that authenticates then fetches the first page; returns `(result, token, error)`. Used by the Viewer's Connect action.
- `update_library_pool(base_url, token, pool)` — `PUT /api/v3/lib-pools` to persist edits to an existing pool. Validates that `id` and `libraryPool` are present, sends the full pool object as JSON, and returns `(success, error)` (HTTP 200/201 = success). Used by the Viewer's **Save Changes** action.

All requests use `verify=False` (self-signed SMDB certs), a 60s timeout, and the raw `Authorization: <token>` header (no `Bearer` prefix), mirroring the registration service.

---

## 5. Data Flow

### 5.1 Export Flow
```
User clicks Export
    → app._export()
        → GlobalSection.get_global_data()           → dict
        → ColumnManagementSection.optional_columns  → list[dict]
        → SamplesSection.samples                    → list[dict]
        → io_service.export_sample_sheet(filepath, global_data, samples, optional_columns)
            → [Header] → [Global] → [Samples]       → .csv file
```

### 5.2 Import Flow
```
User clicks Import
    → SamplesSection.import_samples_csv()
        → io_service.parse_import_csv(filepath)
            → (global_data, samples, extra_columns)
        → app.on_global_import(global_data)
            → GlobalSection.set_global_data(global_data)
        → app.on_columns_detected(extra_columns)
            → ColumnManagementSection adds missing columns
        → SamplesSection.samples = samples
        → SamplesSection.rebuild()
```

### 5.3 Sample Addition Flow
```
User fills input row, clicks Add
    → validate_sample_id() + validate_library_name()
    → barcode sequence auto-filled from DataManager.barcodes
    → build_sample_data()        → sample dict
    → UndoRedoStack.push(snapshot)
    → SamplesSection.samples.append(sample)
    → Treeview.insert()
    → check_duplicates()
    → status bar updates count
```

### 5.4 SampleDB Registration Flow
```
User clicks "Register to SampleDB" (button or File menu)
    → app._register_to_smdb()
        → guards: ≥1 sample, SMDB mode, non-custom application,
                  resolvable applicationMappingId, no duplicates
        → GlobalSection.get_application_mapping_id()  → ID (Boost-aware)
        → SampleDBRegisterDialog (url/email prefilled; password prefilled
          from the in-memory session cache if a prior login succeeded)
            → tube barcode present?
                yes → build_payload() → register_library_pool()
                          → POST /api/v3/lib-pools          ("Registered")
                no  → export_sample_sheet() → upload_sample_sheet()
                          → POST /api/v2/sample-sheets/upload  ("New")
            (both authenticate via UMA first)
        → persist smdb_base_url + smdb_email; on success cache password in
          memory for the session (App._smdb_password, never written to disk)
```

---

## 6. Output File Format

```csv
[Header]
Author,<os_username>
SSGen Build Version,1.6.0
Date,2026-04-08 15:30:00

[Global]
application,destinationTag,baseline_version,...
WGS Native,UG-CLIA,...

[Samples]
Sample_ID,Library_name,Index_Barcode_Num,Index_Barcode_Sequence,application_type
S01,LIB01,Z0001,CAGCTCGAATGCGAT,native
S02,LIB02,Z0002,CATGTGCAGCCATCGAT,native
```

Optional `[Global]` fields: `Max=TRUE` (UGSB5 mode), `output_signature=enable` (MD5 checksum).

---

## 7. Configuration Files

Located in `sample_sheet_generator/config/`:

| File | Purpose |
|---|---|
| `baseline_applications.csv` | Bundled application list (always present) |
| `applications.csv` | SMDB-downloaded application list (optional, takes precedence) |
| `barcodes.csv` | External barcode ID → sequence map (`Z####`) |
| `internalbarcodes.csv` | Internal barcode ID → sequence map (`UG-###`); enables internal mode |
| `destinations.csv` | Destination tag list with descriptions |
| `settings.json` | Persisted UI state (auto-created on first save) |

The config directory is resolved relative to the installed package, making the app launcher-location-independent.

---

## 8. Key Features Summary

| Feature | Implementation Location |
|---|---|
| Autocomplete dropdowns | `widgets/autocomplete_combobox.py` |
| Toggle on/off fields | `widgets/toggle_field.py` |
| Inline cell editing | `panels/inline_edit.py` + `UndoRedoStack` |
| Multi-row bulk edit | `panels/samples_section.py` |
| Real-time duplicate detection | `services/sample_service.find_duplicates()` |
| Undo/Redo (50 steps) | `services/undo_service.UndoRedoStack` |
| Z↔UG barcode conversion | `services/barcode_conversion_service.py` |
| SMDB live download | `smdb_downloader.py` + `widgets/dialogs.SMDBDownloadDialog` |
| SampleDB registration | `services/samplesheet_registration_service.py` + `widgets/dialogs.SampleDBRegisterDialog` |
| lowpass_twist_v2 expansion | `services/expand_twist_lowpass.py` |
| Settings persistence | `services/settings_service.py` → `config/settings.json` |
| Scrollable main window | Canvas + scrollbar in `app.py` |
| Resizable sample table | Drag-grip in `panels/samples_section.py` |

---

## 9. Testing

| File | Scope |
|---|---|
| `tests/test_services.py` | Unit tests for IO, sample service, undo stack |
| `tests/test_barcode.py` | Barcode conversion, detection, Z↔UG round-trips |
| `tests/test_validation.py` | Sample ID and library name validation rules |
| `tests/test_ui.py` | Dropdown consistency and barcode mode switching |
| `tests/test_app.py` | Integration and stress tests (CSV round-trip scenarios) |

---

## 10. Packaging & Distribution

- **Package entrypoint:** `ssgen` → `sample_sheet_generator.__main__:main`
- **Dependencies:** `requests`, `urllib3` (SMDB only); `tkinter` (stdlib)
- **Python requirement:** ≥ 3.6
- **Build artifact:** PyInstaller standalone executable via `scripts/build_exe.py`
- **Windows launcher:** `scripts/Start Sample Sheet Generator.bat`

---

## 11. Version History (Summary)

| Version | Date | Notable Changes |
|---|---|---|
| 1.7.3 | 2026-06-12 | Viewer: look up uploaded (“New”) sheets by library pool ID (`GET /api/v2/sample-sheets/{name}/parse`) and register them by adding a barcode (`POST /api/v3/lib-pools`) |
| 1.7.2 | 2026-06-12 | Viewer: **Copy to Generator** loads a pool's `[Global]` settings and samples into the generator tab |
| 1.7.1 | 2026-06-12 | Viewer: editable Destination Tag / barcode fields with **Save Changes** (`PUT /api/v3/lib-pools`); Pool Details relocated under the pool list |
| 1.7.0 | 2026-06-12 | **Sample Sheet Viewer** tab: browse registered library pools with pagination/search, view samples and pool attributes |
| 1.6.1 | 2026-06-11 | Boost modifier handling and registration refinements |
| 1.6.0 | 2026-06-11 | SampleDB library-pool registration (`POST /api/v3/lib-pools`) + new-sheet upload (`POST /api/v2/sample-sheets/upload`), Boost toggle, `applicationMappingId` exposed from SMDB data, library-pool naming as CSV export filename, persisted UMA email + session password cache |
| 1.5.3 | 2026-03-20 | UGSB5 mode (`Max=TRUE`), `ARCHITECTURE.md` |
| 1.5.1 | 2026-02-20 | Vertical scrollbar, resizable table, settings persistence fixes |
| 1.5.0 | 2026-02-20 | Service layer extraction, test consolidation, UndoRedoStack |
| 1.4.2 | 2026-02-19 | SMDB version-specific application_type fix |
| 1.4.1 | 2026-02-19 | Numeric barcode auto-conversion, smart internal barcode detection |
| 1.4.0 | 2026-02-19 | Internal barcode mode (Z↔UG toggle) |
