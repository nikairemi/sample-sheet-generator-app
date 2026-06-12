"""
Application Loader Service
==========================
Handles loading and saving application configurations from CSV files.

Supports two formats:
    - Baseline: Simple CSV with application_name, description, application_type
      Used as fallback when SMDB data is not available.
      
    - SMDB: Rich format from UMA platform with versions, recipes, and schemas
      Downloaded from Ultima's Sample Management Database.
      Contains sequencing recipes, analysis recipes, and barcode schemas.

File Locations:
    - Baseline: config/baseline_applications.csv
    - SMDB: config/applications.csv (downloaded from SMDB)

Usage:
    # Load applications for dropdown population
    data = load_applications(config_dir, use_smdb=True)
    
    # Access application names for dropdown
    app_names = data.applications
    
    # Get description for tooltip
    desc = data.descriptions.get(selected_app, '')

Author: Nika Iremadze
Date: February 20, 2026
"""

import csv
import logging
import os
import re
import io
from typing import Dict, List, Optional, Set, Tuple

from ..constants import CSV_BASELINE_APPS, CSV_SMDB_APPS, CUSTOM_APPLICATION

logger = logging.getLogger(__name__)


# =============================================================================
# DEFAULT DATA
# =============================================================================

# Default applications used when no CSV file exists
# Provides basic functionality for first-time users
DEFAULT_APPLICATIONS = [
    "R-AMP Unprocessed CRAM",
    "Scale ScalePlex",
    "WGS_RapidAmp_1.10.0.0",
    CUSTOM_APPLICATION,
]

# Default descriptions for the default applications
# Shown as tooltips in the application dropdown
DEFAULT_DESCRIPTIONS = {
    "R-AMP Unprocessed CRAM": "Rapid amplification workflow for unprocessed CRAM files",
    "Scale ScalePlex": "ScalePlex library preparation workflow",
    "WGS_RapidAmp_1.10.0.0": "Whole genome sequencing with RapidAmp v1.10",
    CUSTOM_APPLICATION: "Enter a custom application name",
}


# =============================================================================
# CSV LOADING UTILITIES
# =============================================================================


def _sanitize_text(text: str) -> str:
    """
    Clean corrupted Unicode characters from text loaded from external sources.
    
    SMDB exports sometimes contain Unicode corruption artifacts (U+FFFD, etc.)
    that appear as garbled symbols in the UI. This function removes them.

    Args:
        text: String to sanitize.

    Returns:
        Cleaned string with corruption artifacts removed.
    """
    if not text:
        return text
        
    # U+FFFD is the "replacement character" - appears when encoding fails
    text = text.replace('\ufffd', '')
    
    # Remove other common Unicode corruption artifacts
    # U+FFFE and U+FFFF are non-characters that should never appear in text
    text = re.sub(r'[\ufffe\uffff]', '', text)
    
    # Clean up any double spaces that result from character removal
    text = re.sub(r'  +', ' ', text)
    
    return text.strip()


def _load_csv_with_encoding(filepath: str) -> Tuple[bool, Optional[csv.DictReader], Optional[object]]:
    """
    Load CSV file trying multiple encodings until one works.
    
    SMDB exports use different encodings depending on platform and locale.
    This function tries common encodings in order of likelihood.

    Args:
        filepath: Path to CSV file.

    Returns:
        Tuple of (success, reader, file_handle):
        - success: True if file was opened successfully
        - reader: csv.DictReader for parsing rows
        - file_handle: Open file object (CALLER MUST CLOSE)
        
    Important:
        The caller is responsible for closing file_handle when done.
    """
    # Try encodings in order of likelihood for SMDB exports
    # utf-8-sig: UTF-8 with BOM (common from Windows Excel)
    # utf-8: Standard UTF-8 without BOM
    # latin-1: Western European, never fails but may misinterpret
    # cp1252: Windows Western European codepage
    # iso-8859-1: Legacy Latin-1
    encodings = ['utf-8-sig', 'utf-8', 'latin-1', 'cp1252', 'iso-8859-1']

    for encoding in encodings:
        f = None
        try:
            f = open(filepath, 'r', newline='', encoding=encoding)
            reader = csv.DictReader(f)
            _ = next(reader, None)
            f.seek(0)
            reader = csv.DictReader(f)
            logger.debug("Successfully loaded %s using %s encoding",
                        os.path.basename(filepath), encoding)
            return True, reader, f
        except (UnicodeDecodeError, UnicodeError):
            if f is not None:
                f.close()
            continue
        except Exception as e:
            if f is not None:
                f.close()
            logger.warning("Error loading %s with %s: %s",
                          os.path.basename(filepath), encoding, e)
            break

    return False, None, None


# =============================================================================
# DATA CONTAINER CLASS
# =============================================================================


class ApplicationData:
    """
    Container for application configuration data.
    
    Holds all application names, descriptions, types, and SMDB version info.
    Used by the UI to populate dropdowns and show descriptions.
    """

    def __init__(self):
        # List of application names (for dropdown population)
        self.applications: List[str] = []
        
        # Application name → description mapping (for tooltips)
        self.descriptions: Dict[str, str] = {}
        
        # Application name → application_type mapping
        self.types: Dict[str, str] = {}
        
        # Sorted list of unique application types (for filtering)
        self.type_options: List[str] = []
        
        # ===== SMDB-specific fields =====
        # Application name → list of version strings
        self.versions: Dict[str, List[str]] = {}
        
        # (app_name, version) tuple → description for that version
        self.version_descriptions: Dict[Tuple[str, str], str] = {}
        
        # (app_name, version) tuple → application_type for that version
        self.version_types: Dict[Tuple[str, str], str] = {}

        # (app_name, version) tuple → SMDB application mapping ID (used for
        # registering library pools via the SampleDB API)
        self.version_ids: Dict[Tuple[str, str], str] = {}

        # (app_name, version) tuple → SMDB Boost application mapping ID, when a
        # Boost variant exists for that application version.
        self.version_boost_ids: Dict[Tuple[str, str], str] = {}

        # Application name → preamp workflow ('free' or 'flex')
        self.workflows: Dict[str, str] = {}

        # (app_name, version) tuple → preamp workflow ('free' or 'flex')
        self.version_workflows: Dict[Tuple[str, str], str] = {}

        # (app_name, version) tuple → sequencing recipe name
        self.version_seq_recipes: Dict[Tuple[str, str], str] = {}

        # (app_name, version) tuple → analysis recipe name
        self.version_analysis_recipes: Dict[Tuple[str, str], str] = {}


# =============================================================================
# MAIN LOADING FUNCTION
# =============================================================================


def load_applications(config_dir: str, use_smdb: bool = False) -> ApplicationData:
    """
    Load applications from CSV file.
    
    Selects the appropriate file format (baseline or SMDB) and loads
    all application data into an ApplicationData container.

    Args:
        config_dir: Directory containing config files.
        use_smdb: If True, load SMDB format (rich metadata);
                  if False, load baseline format (simple).

    Returns:
        ApplicationData container with all loaded data.
        Falls back to default applications if file loading fails.
    """
    data = ApplicationData()

    # Choose file based on mode
    if use_smdb:
        apps_file = os.path.join(config_dir, CSV_SMDB_APPS)
    else:
        apps_file = os.path.join(config_dir, CSV_BASELINE_APPS)

    # Handle missing file
    if not os.path.exists(apps_file):
        if use_smdb:
            logger.info("SMDB applications file not found: %s", apps_file)
        # Return defaults instead of empty data
        data.applications = list(DEFAULT_APPLICATIONS)
        data.descriptions = dict(DEFAULT_DESCRIPTIONS)
        return data

    # Load CSV with multi-encoding support
    success, reader, file_handle = _load_csv_with_encoding(apps_file)
    if not (success and reader):
        logger.warning("Failed to load applications, using defaults")
        data.applications = list(DEFAULT_APPLICATIONS)
        data.descriptions = dict(DEFAULT_DESCRIPTIONS)
        return data

    try:
        # Track all unique application types for filtering dropdown
        type_set: Set[str] = set()

        # Delegate to format-specific loader
        if use_smdb:
            data = _load_smdb_format(reader, type_set)
        else:
            data = _load_baseline_format(reader, type_set)

        # Sort and store unique application types
        data.type_options = sorted(list(type_set))

        # Ensure "Custom" option always exists for user-defined applications
        if CUSTOM_APPLICATION not in data.applications:
            data.applications.append(CUSTOM_APPLICATION)
            data.descriptions[CUSTOM_APPLICATION] = "Enter a custom application name"

    finally:
        # Always close file handle
        if file_handle and isinstance(file_handle, io.IOBase):
            file_handle.close()
    return data


# =============================================================================
# FORMAT-SPECIFIC LOADERS
# =============================================================================


def _load_baseline_format(reader: csv.DictReader, type_set: Set[str]) -> ApplicationData:
    """
    Load baseline CSV format.
    
    Baseline format is simple: application_name, description, application_type
    Used when SMDB data is not available.

    Args:
        reader: CSV DictReader positioned at first data row.
        type_set: Set to collect unique application types into.

    Returns:
        ApplicationData with baseline data loaded.
    """
    data = ApplicationData()

    for row in reader:
        # Extract and sanitize application name
        app_name = _sanitize_text(row.get('application_name', '').strip())
        if not app_name:
            continue  # Skip empty rows

        data.applications.append(app_name)

        # Extract description (optional)
        desc = _sanitize_text(row.get('description', '').strip())
        if desc:
            data.descriptions[app_name] = desc

        # Extract application type (optional)
        app_type = _sanitize_text(row.get('application_type', '').strip())
        if app_type:
            data.types[app_name] = app_type
            type_set.add(app_type)  # Collect for filtering dropdown

    return data


def _load_smdb_format(reader: csv.DictReader, type_set: Set[str]) -> ApplicationData:
    """
    Load SMDB CSV format with versions and recipes.
    
    SMDB format contains rich metadata:
    - Multiple versions per application
    - Sequencing recipes, analysis recipes, barcode schemas
    - Application types for filtering
    
    The same application name may appear multiple times with different versions.
    We deduplicate but store per-version metadata.

    Args:
        reader: CSV DictReader positioned at first data row.
        type_set: Set to collect unique application types into.

    Returns:
        ApplicationData with SMDB data loaded.
    """
    data = ApplicationData()
    seen_names: Set[str] = set()  # Track seen app names to deduplicate

    for row in reader:
        # Extract and sanitize application name
        app_name = _sanitize_text(row.get('Application Name', '').strip())
        if not app_name:
            continue

        # ===== Collect version even for duplicate app names =====
        version = row.get('Version', '').strip()
        if version:
            data.versions.setdefault(app_name, []).append(version)

        # ===== Build rich description from recipe and barcode fields =====
        seq_recipe = _sanitize_text(
            row.get('Param - Seq - V - Customrecipe', '').strip())
        analysis_recipe = _sanitize_text(
            row.get('Param - Analysis - Customrecipe', '').strip())
        barcode_schema = _sanitize_text(
            row.get('Param - Analysis - Barcodeschema', '').strip())

        # Special handling for version 1.9.0.0: fallback to Recipe field
        # because Customrecipe was not used in that version
        if not seq_recipe and version == "1.9.0.0":
            seq_recipe = _sanitize_text(
                row.get('Param - Seq - V - Recipe', '').strip())

        # Assemble description from available parts
        desc_parts = []
        if seq_recipe:
            desc_parts.append(f"Sequencing Recipe: {seq_recipe}")
        if analysis_recipe:
            desc_parts.append(f"Analysis Recipe: {analysis_recipe}")
        if barcode_schema:
            desc_parts.append(f"Barcode Schema: {barcode_schema}")

        # Store version-specific description
        if desc_parts and version:
            data.version_descriptions[(app_name, version)] = '. '.join(desc_parts)

        # ===== Store version-specific recipe names (separately) =====
        if version:
            if seq_recipe:
                data.version_seq_recipes[(app_name, version)] = seq_recipe
            if analysis_recipe:
                data.version_analysis_recipes[(app_name, version)] = analysis_recipe

        # ===== Store version-specific application_type =====
        app_type = _sanitize_text(
            row.get('Param - Analysis - Applicationtype', '').strip())
        if app_type and version:
            data.version_types[(app_name, version)] = app_type
            type_set.add(app_type)

        # ===== Store version-specific application mapping ID =====
        # Required to register a library pool with the SampleDB API.
        app_id = row.get('ID', '').strip()
        if app_id and version:
            data.version_ids[(app_name, version)] = app_id

        # ===== Store the Boost variant's mapping ID (if any) =====
        boost_id = row.get('Boost ID', '').strip()
        if boost_id and version:
            data.version_boost_ids[(app_name, version)] = boost_id

        # ===== Store version-specific preamp workflow ('free'/'flex') =====
        workflow = _sanitize_text(
            row.get('Param - Preamp - Workflow', '').strip())
        if workflow and version:
            data.version_workflows[(app_name, version)] = workflow

        # ===== Skip duplicate application names (but we stored version data) =====
        if app_name in seen_names:
            continue
        seen_names.add(app_name)
        data.applications.append(app_name)

        # Set default description (from first/newest version encountered)
        if desc_parts:
            data.descriptions[app_name] = '. '.join(desc_parts)

        # Set default application_type (from first/newest version encountered)
        if app_type:
            data.types[app_name] = app_type

        # Set default preamp workflow (from first/newest version encountered)
        if workflow:
            data.workflows[app_name] = workflow

    return data


# =============================================================================
# SAVE AND UTILITY FUNCTIONS
# =============================================================================


def save_applications(config_dir: str, data: ApplicationData) -> bool:
    """
    Save applications to baseline CSV format.
    
    Note: Only saves to baseline format. SMDB data is downloaded,
    not manually edited, so we don't save back to SMDB format.

    Args:
        config_dir: Directory containing config files.
        data: ApplicationData to save.

    Returns:
        True on success, False on error.
    """
    apps_file = os.path.join(config_dir, CSV_BASELINE_APPS)
    try:
        with open(apps_file, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            # Write header row
            writer.writerow(["application_name", "description"])
            # Write each application
            for app in data.applications:
                desc = data.descriptions.get(app, "")
                writer.writerow([app, desc])
        return True
    except Exception as e:
        logger.error("Error saving applications: %s", e)
        return False


def has_smdb_applications(config_dir: str) -> bool:
    """
    Check if SMDB applications file exists.
    
    Used to determine if rich SMDB data is available or if
    we should fall back to baseline format.

    Args:
        config_dir: Directory containing config files.

    Returns:
        True if SMDB applications CSV exists.
    """
    return os.path.exists(os.path.join(config_dir, CSV_SMDB_APPS))


def get_smdb_csv_path(config_dir: str) -> str:
    """
    Return the path for SMDB applications CSV.
    
    Used by the SMDB downloader to know where to save downloaded data.

    Args:
        config_dir: Directory containing config files.

    Returns:
        Full path to the SMDB applications CSV file.
    """
    return os.path.join(config_dir, CSV_SMDB_APPS)
