"""
Barcode Conversion Service
==========================
Bidirectional conversion between Z#### and UG-### barcode formats.

This module provides pure functions for converting barcodes in sample lists,
keeping UI concerns (dialogs, dropdowns) in the calling code.

Barcode Formats:
    - External (Z####): Standard external barcode IDs (e.g., Z0145, Z0146)
    - Internal (UG-###): Ultima internal barcode IDs (e.g., UG-001, UG-002)

Usage:
    # Convert Z barcodes to UG format
    samples = convert_z_to_ug(samples, z_to_ug_map, ug_sequences)
    
    # Convert UG barcodes back to Z format
    samples, failed = convert_ug_to_z(samples, ug_to_z_map, z_sequences)
    if failed:
        # Handle samples that couldn't be converted
        show_warning(failed)

Author: Nika Iremadze
Date: February 20, 2026
"""

import logging
from typing import Dict, List, Tuple

from ..constants import COL_BARCODE_NUM, COL_BARCODE_SEQ, COL_SAMPLE_ID

logger = logging.getLogger(__name__)


# =============================================================================
# CONVERSION FUNCTIONS
# =============================================================================

def convert_z_to_ug(
    samples: List[Dict],
    z_to_ug_map: Dict[str, str],
    ug_sequences: Dict[str, str],
) -> List[Dict]:
    """
    Convert Z#### barcodes to UG-### IDs in a list of samples.
    
    This is the "external → internal" conversion direction.
    All Z barcodes that exist in the mapping will be converted.

    Args:
        samples: List of sample dicts (mutated in-place).
        z_to_ug_map: Mapping of Z barcode → UG ID (e.g., {'Z0145': 'UG-001'}).
        ug_sequences: Mapping of UG ID → sequence for updating barcode sequences.

    Returns:
        The same samples list (for method chaining).
        
    Note:
        Samples are modified in-place. The returned list is the same object.
    """
    converted_count = 0
    
    for sample in samples:
        # Get current barcode from sample
        barcode = sample.get(COL_BARCODE_NUM, '')
        
        # Check if this Z barcode has a UG equivalent
        if barcode in z_to_ug_map:
            ug_id = z_to_ug_map[barcode]
            
            # Update the barcode number to UG format
            sample[COL_BARCODE_NUM] = ug_id
            
            # Also update the sequence if available in internal barcodes
            if ug_id in ug_sequences:
                sample[COL_BARCODE_SEQ] = ug_sequences[ug_id]
                
            converted_count += 1

    logger.info("Converted %d barcodes from Z → UG", converted_count)
    return samples


def convert_ug_to_z(
    samples: List[Dict],
    ug_to_z_map: Dict[str, str],
    z_sequences: Dict[str, str],
) -> Tuple[List[Dict], List[str]]:
    """
    Convert UG-### IDs back to Z#### barcodes where possible.
    
    This is the "internal → external" conversion direction.
    Not all UG barcodes have Z equivalents - those that don't are tracked
    and returned so the caller can warn the user.

    Args:
        samples: List of sample dicts (mutated in-place).
        ug_to_z_map: Mapping of UG ID → Z barcode (e.g., {'UG-001': 'Z0145'}).
        z_sequences: Mapping of Z barcode → sequence for updating barcode sequences.

    Returns:
        Tuple of (samples, unconvertible_sample_ids):
        - samples: The same list (for method chaining).
        - unconvertible_sample_ids: List of Sample_IDs that could not be converted
          because their UG barcodes have no Z equivalents.
          
    Note:
        Unconvertible samples keep their UG-### format barcodes.
        The caller should display a warning to the user about these samples.
    """
    unconvertible_samples = []  # Track samples that can't be converted
    converted_count = 0

    logger.info("Converting %d samples from UG → Z", len(samples))
    
    for sample in samples:
        barcode = sample.get(COL_BARCODE_NUM, '')
        sample_id = sample.get(COL_SAMPLE_ID, 'Unknown')

        # Only process barcodes that are in UG format
        if barcode.startswith('UG-'):
            if barcode in ug_to_z_map:
                # Found Z equivalent - convert it
                z_barcode = ug_to_z_map[barcode]
                sample[COL_BARCODE_NUM] = z_barcode
                
                # Update sequence from external barcodes
                if z_barcode in z_sequences:
                    sample[COL_BARCODE_SEQ] = z_sequences[z_barcode]
                    
                converted_count += 1
                logger.debug("  Sample %s: %s → %s", sample_id, barcode, z_barcode)
            else:
                # No Z equivalent exists - keep UG ID and track for warning
                logger.debug("  Sample %s: %s has no Z equivalent", sample_id, barcode)
                unconvertible_samples.append(sample_id)
        # Samples without UG- prefix are left unchanged

    logger.info("Converted %d barcodes from UG → Z (%d unconvertible)",
                converted_count, len(unconvertible_samples))
    return samples, unconvertible_samples


# =============================================================================
# DETECTION UTILITIES
# =============================================================================


def detect_internal_barcodes(samples: List[Dict]) -> bool:
    """
    Check if any samples contain UG-### format barcodes.
    
    Use this to determine if internal barcode mode should be enabled
    when importing or pasting samples.

    Args:
        samples: List of sample dicts to check.

    Returns:
        True if ANY sample has a barcode starting with 'UG-'.
        Returns False for empty lists or lists with only Z/custom barcodes.
    """
    for sample in samples:
        barcode = sample.get(COL_BARCODE_NUM, '')
        if barcode.startswith('UG-'):
            return True  # Found at least one - early exit
    return False


def count_internal_barcodes(samples: List[Dict]) -> int:
    """
    Count how many samples have UG-### format barcodes.
    
    Useful for displaying statistics to the user about how many
    samples will be affected by a mode switch.

    Args:
        samples: List of sample dicts to count.

    Returns:
        Number of samples with UG-### barcodes (0 if none).
    """
    count = 0
    for sample in samples:
        barcode = sample.get(COL_BARCODE_NUM, '')
        if barcode.startswith('UG-'):
            count += 1
    return count
