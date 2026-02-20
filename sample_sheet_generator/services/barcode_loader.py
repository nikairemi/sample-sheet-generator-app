"""
Barcode Loader Service
======================
Handles loading and saving barcode configurations from CSV files.

Supports both external (Z####) and internal (UG-###) barcode formats,
with bidirectional mapping between them.

File Formats:
    - barcodes.csv: External barcodes
        Columns: Index_Barcode_Num, Index_Barcode_Sequence
        Example: Z0145, CATGCTATAGCAATGAT
        
    - internalbarcodes.csv: Internal barcodes with Z mappings
        Columns: UG, Index_Barcode_Num, Index_Barcode_Sequence
        Example: UG-001, Z0145, CATGCTATAGCAATGAT
        Note: Index_Barcode_Num may be empty if no Z equivalent exists

Author: Nika Iremadze
Date: February 20, 2026
"""

import csv
import logging
import os
from typing import Dict, Tuple

from ..constants import CSV_BARCODES, CSV_INTERNAL_BARCODES

logger = logging.getLogger(__name__)


# =============================================================================
# DEFAULT DATA
# =============================================================================

# Default barcodes used when barcodes.csv doesn't exist
# These are common UG100 platform barcodes
DEFAULT_BARCODES = {
    "Z0145": "CATGCTATAGCAATGAT",
    "Z0146": "CATCTGCACATGGCGAT",
    "Z0147": "CGCTGCATGAAGATGAT",
    "Z0148": "CTATTCAGATGCATGAT",
    "Z0149": "CTCGCGCAATGCGAT",
    "Z0150": "CGCGCAGATGGCATGAT",
    "Z0151": "CAGTGAATCATCGAT",
    "QSR-1-SCALEPLEX": "CACATCACA",
    "QSR-2-SCALEPLEX": "CTGCAGTGA",
    "Custom": "",  # Special entry allowing users to enter custom barcodes
}


# =============================================================================
# DATA CONTAINER CLASS
# =============================================================================


class BarcodeData:
    """
    Container for barcode configuration data.
    
    Holds both external and internal barcodes plus the bidirectional
    mappings between them.
    """

    def __init__(self):
        # External (Z) barcodes: maps barcode ID to DNA sequence
        # Example: {'Z0145': 'CATGCTATAGCAATGAT'}
        self.barcodes: Dict[str, str] = {}

        # Internal (UG) barcodes: maps UG ID to DNA sequence
        # Example: {'UG-001': 'CATGCTATAGCAATGAT'}
        self.barcodes_internal: Dict[str, str] = {}

        # Bidirectional mappings for converting between formats
        self.z_to_ug: Dict[str, str] = {}  # Z barcode → UG ID
        self.ug_to_z: Dict[str, str] = {}  # UG ID → Z barcode

        # Flag indicating if internal barcodes file was found and loaded
        self.internal_available: bool = False


# =============================================================================
# EXTERNAL BARCODE FUNCTIONS
# =============================================================================


def load_barcodes(config_dir: str) -> Dict[str, str]:
    """
    Load external (Z####) barcode sequences from CSV file.
    
    If the file doesn't exist, creates it with default barcodes.

    Args:
        config_dir: Directory containing config files.

    Returns:
        Dict mapping barcode_num to DNA sequence.
        Example: {'Z0145': 'CATGCTATAGCAATGAT', 'Custom': ''}
    """
    barcodes_file = os.path.join(config_dir, CSV_BARCODES)

    # Create defaults if file doesn't exist
    if not os.path.exists(barcodes_file):
        logger.info("Barcodes file not found, creating with defaults")
        barcodes = dict(DEFAULT_BARCODES)
        save_barcodes(config_dir, barcodes)
        return barcodes

    # Load from existing file
    try:
        with open(barcodes_file, 'r', newline='', encoding='utf-8') as f:
            reader = csv.reader(f)
            next(reader, None)  # Skip header row
            
            # Build dict from CSV rows: column 0 = barcode ID, column 1 = sequence
            barcodes = {row[0]: row[1] for row in reader if len(row) >= 2}
            
            logger.info("Loaded %d barcodes from file", len(barcodes))
            return barcodes
    except Exception as e:
        logger.warning("Error loading barcodes: %s. Using defaults.", e)
        return dict(DEFAULT_BARCODES)


def save_barcodes(config_dir: str, barcodes: Dict[str, str]) -> bool:
    """
    Save external barcode sequences to CSV file.

    Args:
        config_dir: Directory containing config files.
        barcodes: Dict mapping barcode_num to sequence.

    Returns:
        True on success, False on error.
    """
    barcodes_file = os.path.join(config_dir, CSV_BARCODES)
    try:
        with open(barcodes_file, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            # Write header row matching expected format
            writer.writerow(["Index_Barcode_Num", "Index_Barcode_Sequence"])
            # Write each barcode as a row
            for barcode_num, sequence in barcodes.items():
                writer.writerow([barcode_num, sequence])
        return True
    except Exception as e:
        logger.error("Error saving barcodes: %s", e)
        return False


# =============================================================================
# INTERNAL BARCODE FUNCTIONS
# =============================================================================


def load_internal_barcodes(config_dir: str) -> Tuple[Dict[str, str], Dict[str, str], Dict[str, str], bool]:
    """
    Load internal (UG-###) barcode mappings from CSV file.
    
    Internal barcodes are optional - if the file doesn't exist,
    internal barcode mode is simply disabled.

    Args:
        config_dir: Directory containing config files.

    Returns:
        Tuple of (barcodes_internal, z_to_ug, ug_to_z, available):
        - barcodes_internal: UG ID → sequence mapping
        - z_to_ug: Z barcode → UG ID mapping  
        - ug_to_z: UG ID → Z barcode mapping
        - available: True if file exists and was loaded successfully
        
    Note:
        Some internal barcodes may not have Z equivalents.
        These will be in barcodes_internal but NOT in the mapping dicts.
    """
    internal_file = os.path.join(config_dir, CSV_INTERNAL_BARCODES)

    # Internal barcodes are optional - not an error if missing
    if not os.path.exists(internal_file):
        logger.info("Internal barcodes file not found. Internal barcode mode disabled.")
        return {}, {}, {}, False

    try:
        barcodes_internal: Dict[str, str] = {}  # UG ID → sequence
        z_to_ug: Dict[str, str] = {}            # Z barcode → UG ID
        ug_to_z: Dict[str, str] = {}            # UG ID → Z barcode

        with open(internal_file, 'r', newline='', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            
            for row in reader:
                # Extract values from CSV columns
                ug_id = row.get('UG', '').strip()
                z_barcode = row.get('Index_Barcode_Num', '').strip()
                sequence = row.get('Index_Barcode_Sequence', '').strip()

                # Skip invalid rows (must have UG ID and sequence)
                if not ug_id or not sequence:
                    continue

                # Store UG barcode and its DNA sequence
                barcodes_internal[ug_id] = sequence

                # Create bidirectional mapping only if Z equivalent exists
                if z_barcode:
                    z_to_ug[z_barcode] = ug_id
                    ug_to_z[ug_id] = z_barcode

        logger.info("Loaded %d internal barcodes (%d with Z mappings)",
                   len(barcodes_internal), len(z_to_ug))
        return barcodes_internal, z_to_ug, ug_to_z, True

    except Exception as e:
        logger.warning("Error loading internal barcodes: %s. Internal barcode mode disabled.", e)
        return {}, {}, {}, False


# =============================================================================
# CONVENIENCE FUNCTIONS
# =============================================================================


def load_all_barcodes(config_dir: str) -> BarcodeData:
    """
    Load both external and internal barcodes into a single container.
    
    Convenience function that calls both load_barcodes() and
    load_internal_barcodes() and packages results into BarcodeData.

    Args:
        config_dir: Directory containing config files.

    Returns:
        BarcodeData container with all barcode data loaded.
    """
    data = BarcodeData()
    
    # Load external (Z) barcodes
    data.barcodes = load_barcodes(config_dir)

    # Load internal (UG) barcodes and mappings
    (
        data.barcodes_internal,
        data.z_to_ug,
        data.ug_to_z,
        data.internal_available,
    ) = load_internal_barcodes(config_dir)

    return data


def get_active_barcodes(data: BarcodeData, internal_mode: bool) -> Dict[str, str]:
    """
    Return the appropriate barcode dictionary based on current mode.
    
    Used by dropdowns and validation to show the correct barcode set.

    Args:
        data: BarcodeData container with loaded barcodes.
        internal_mode: True for internal (UG) barcodes, False for external (Z).

    Returns:
        Dict mapping barcode_num to sequence for the active mode.
    """
    # Only return internal barcodes if mode is enabled AND they're available
    if internal_mode and data.internal_available:
        return data.barcodes_internal
    return data.barcodes
