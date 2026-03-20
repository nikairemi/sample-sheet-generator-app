# Sample Sheet Generator Architecture

This document is an AI-agent-focused map of the codebase.

## Purpose

Use this file to quickly locate where behavior lives before making changes.

## High-Level Design

The app follows a thin-compositor architecture:

- `sample_sheet_generator/app.py`
  - Wires UI panels and callbacks.
  - Orchestrates cross-panel flows (import/export, settings load/save, mode toggles).
- `sample_sheet_generator/panels/*`
  - Tkinter UI sections and UI-local state.
- `sample_sheet_generator/services/*`
  - Business logic and pure functions (CSV import/export, validation, barcode conversion, undo stack, settings IO).
- `sample_sheet_generator/data_manager.py`
  - Facade over config CSV data and lookup dictionaries.
- `sample_sheet_generator/widgets/*`
  - Reusable UI widgets.

## Runtime Flow

1. Entry points
- `run.py` -> launches app directly.
- `sample_sheet_generator/__main__.py` -> module entry point (`python -m sample_sheet_generator`).

2. App bootstrap
- `SampleSheetGenerator` in `sample_sheet_generator/app.py`:
  - Creates `DataManager`.
  - Builds menu and sections.
  - Loads settings from `config/settings.json` via `services/settings_service.py`.

3. User actions
- Global metadata changes are handled by `panels/global_section.py`.
- Sample row actions/import/paste are handled by `panels/samples_section.py`.
- Optional columns are handled by `panels/column_management.py`.

4. Export
- `app.py::_export()` gathers:
  - global dict from `GlobalSection.get_global_data()`
  - samples from `SamplesSection.samples`
  - optional columns from `ColumnManagementSection.optional_columns`
- Writes CSV via `services/io_service.py::export_sample_sheet()`.

5. Import
- `SamplesSection.import_samples_csv()` parses CSV via `services/io_service.py::parse_import_csv()`.
- Parsed `[Global]` values are pushed to `GlobalSection.set_global_data()`.
- Parsed sample rows are loaded into `SamplesSection.samples` and rendered into Treeview.

## Key Modules

### `sample_sheet_generator/app.py`
Top-level application coordinator.

Common edit points:
- Add menu commands
- Cross-panel callback wiring
- Save/load settings orchestration
- Barcode mode toggle behavior

### `sample_sheet_generator/panels/global_section.py`
Owns `[Global]` UI and mapping between widgets and CSV fields.

Important methods:
- `get_global_data()` -> dict used by export
- `set_global_data(gd)` -> apply imported global fields
- `get_state()` / `set_state()` -> persisted settings state

Current global booleans include:
- `output_signature` (Enable Output Signature)
- `Max` via UI label "Enable UGSB5 mode" (writes `Max=TRUE` when checked)

### `sample_sheet_generator/panels/samples_section.py`
Owns input row, samples table, paste/import behavior, duplicate highlighting.

Important methods:
- `add_sample()`
- `import_samples_csv()`
- `paste_samples()`
- `rebuild()`
- `check_duplicates()`

### `sample_sheet_generator/panels/column_management.py`
Owns optional sample column definitions and related UI.

### `sample_sheet_generator/data_manager.py`
Loads and provides lookups from config CSVs.

Exposes:
- application lists/types/descriptions/versions
- destination lists/descriptions
- barcode maps (`barcodes`, `barcodes_internal`, `z_to_ug`, `ug_to_z`)

### `sample_sheet_generator/services/io_service.py`
CSV import/export parser/writer.

Important functions:
- `export_sample_sheet()`
- `parse_import_csv()`
- `parse_clipboard()`

### `sample_sheet_generator/services/barcode_conversion_service.py`
Pure conversion logic for `Z#### <-> UG-###` mappings.

### `sample_sheet_generator/services/settings_service.py`
JSON settings persistence (`load_settings`, `save_settings`).

## Data Contracts

### Global data dict (export/import)
Produced by `GlobalSection.get_global_data()` and consumed by `io_service.export_sample_sheet()`.

Examples:
- `application`
- `destinationTag`
- `baseline_version`
- `CR0ID`
- `output_signature` (`enable`)
- `Max` (`TRUE` when enabled)

### Samples list
List of dict rows with core keys:
- `Sample_ID`
- `Library_name`
- `Index_Barcode_Num`
- `Index_Barcode_Sequence`

Optional columns are appended by name.

## Config Files

Located in `sample_sheet_generator/config/`:
- `baseline_applications.csv`
- `applications.csv` (SMDB downloaded)
- `barcodes.csv`
- `internalbarcodes.csv`
- `destinations.csv`
- `settings.json` (user state)

## Testing Map

- `tests/test_services.py`
  - service-layer unit tests (including IO service tests)
- `tests/test_barcode.py`
  - barcode conversion behavior
- `tests/test_validation.py`
  - sample/library validation tests
- `tests/test_ui.py`
  - data/model behavior driving UI
- `tests/test_app.py`
  - integration/stress-style CSV scenarios

## Change Recipes (Fast Path)

1. Add new global field
- Update constants (if needed) in `constants.py`
- Add UI + state + import/export mapping in `panels/global_section.py`
- Add/adjust tests in `tests/test_services.py` and relevant UI/integration tests

2. Change sample export format
- Edit `services/io_service.py::export_sample_sheet()`
- Verify import compatibility in `parse_import_csv()`
- Update tests and sample fixtures

3. Add optional sample column behavior
- Add column definition path in `panels/column_management.py`
- Ensure rendering/editing in `panels/samples_section.py` and `panels/inline_edit.py`

4. Add config-backed lookup
- Extend `data_manager.py` and relevant loader service
- Wire UI dropdowns in panels

## Notes for Agents

- Prefer changing service functions for logic, panel files for UI wiring, and app.py for orchestration.
- Keep ASCII-safe CSV behavior intact in `io_service.py` unless intentionally changing encoding behavior.
- Preserve backwards compatibility in settings: missing keys should default safely.
- Do not assume all users run SMDB mode or internal barcode mode.
