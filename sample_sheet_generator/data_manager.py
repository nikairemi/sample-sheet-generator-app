"""
Data Manager Module
===================
Facade for loading and managing external configuration data.

Delegates to specialized loader services:
- application_loader: Application configurations (baseline + SMDB)
- barcode_loader: Barcode sequences (external + internal)

Destinations are handled directly (simpler case).

Author: Nika Iremadze
Date: February 15, 2026
Refactored: February 20, 2026
"""

import csv
import logging
import os

from .constants import CSV_DESTINATIONS
from .services.application_loader import (
    load_applications as _load_apps,
    save_applications as _save_apps,
    has_smdb_applications as _has_smdb,
    get_smdb_csv_path as _get_smdb_path,
    ApplicationData,
)
from .services.barcode_loader import (
    load_barcodes as _load_barcodes,
    save_barcodes as _save_barcodes,
    load_internal_barcodes as _load_internal,
)

logger = logging.getLogger(__name__)


class DataManager:
    """
    Facade for loading and managing configuration data from CSV files.
    
    Delegates to specialized loader services while maintaining a unified
    interface for the rest of the application.
    """
    
    def __init__(self, config_dir=None):
        """
        Initialize the data manager.
        
        Args:
            config_dir: Directory where configuration CSV files are stored.
                       If None, uses 'config' folder relative to script location.
        """
        # Make config path relative to script location for robustness
        if config_dir is None:
            script_dir = os.path.dirname(os.path.abspath(__file__))
            config_dir = os.path.join(script_dir, "config")
        
        self.config_dir = config_dir
        
        # Application data (populated by load_applications)
        self.applications = []
        self.application_descriptions = {}
        self.application_types = {}
        self.application_type_options = []
        self.application_versions = {}
        self.application_version_descriptions = {}
        self.application_version_types = {}
        self.application_version_ids = {}
        self.application_version_boost_ids = {}
        self.application_workflows = {}
        self.application_version_workflows = {}
        self.application_version_seq_recipes = {}
        self.application_version_analysis_recipes = {}
        self.use_smdb_applications = False
        
        # Destination data
        self.destinations = []
        self.destination_descriptions = {}
        
        # Barcode data (populated by load_barcodes / load_internal_barcodes)
        self.barcodes = {}
        self.barcodes_internal = {}
        self.z_to_ug = {}
        self.ug_to_z = {}
        self.internal_barcodes_available = False
        self.internal_mode = False
        
        # Create config directory if it doesn't exist
        if not os.path.exists(self.config_dir):
            os.makedirs(self.config_dir)
            logger.info("Created config directory at: %s", os.path.abspath(self.config_dir))
        else:
            logger.info("Using config directory: %s", os.path.abspath(self.config_dir))
        
        # Load data from CSV files
        self.load_destinations()
        self.load_applications()
        self.load_barcodes()
        self.load_internal_barcodes()
    
    def _load_csv_with_encoding(self, filepath):
        """
        Helper method to load CSV file with multiple encoding attempts.
        
        Args:
            filepath: Path to CSV file
            
        Returns:
            tuple: (success: bool, reader: csv.DictReader or None, file_handle or None)
        """
        encodings = ['utf-8-sig', 'utf-8', 'latin-1', 'cp1252', 'iso-8859-1']
        
        for encoding in encodings:
            try:
                f = open(filepath, 'r', newline='', encoding=encoding)
                reader = csv.DictReader(f)
                # Test read first row to validate encoding
                _ = next(reader, None)
                # Reset file pointer
                f.seek(0)
                # Re-create reader after seek
                reader = csv.DictReader(f)
                print(f"Successfully loaded {os.path.basename(filepath)} using {encoding} encoding")
                return True, reader, f
            except (UnicodeDecodeError, UnicodeError):
                if 'f' in locals():
                    f.close()
                continue
            except Exception as e:
                if 'f' in locals():
                    f.close()
                logger.warning("Error loading %s with %s: %s",
                               os.path.basename(filepath), encoding, e)
                break
        
        return False, None, None
    
    def load_destinations(self):
        """Load available destinations from CSV file."""
        dest_file = os.path.join(self.config_dir, CSV_DESTINATIONS)
        
        # Default values
        default_destinations = ["localNas", "customer", "ultima", "arc-customer", "Custom"]
        default_descriptions = {
            "localNas": "Upload to local NAS storage",
            "customer": "Direct customer delivery",
            "ultima": "Ultima Genomics internal storage",
            "arc-customer": "Archive and deliver to customer",
            "Custom": "Enter a custom destination"
        }
        
        # If file doesn't exist, create with default values
        if not os.path.exists(dest_file):
            self.destinations = default_destinations
            self.destination_descriptions = default_descriptions
            self.save_destinations()
        else:
            # Load from file using helper method
            success, reader, file_handle = self._load_csv_with_encoding(dest_file)
            
            if success and reader:
                try:
                    self.destinations = []
                    self.destination_descriptions = {}
                    for row in reader:
                        dest_name = row.get('destination', '').strip()
                        if not dest_name:
                            continue
                        
                        self.destinations.append(dest_name)
                        desc = row.get('description', '').strip()
                        if desc:
                            self.destination_descriptions[dest_name] = desc
                    
                    # Ensure Custom option exists
                    if "Custom" not in self.destinations:
                        self.destinations.append("Custom")
                        self.destination_descriptions["Custom"] = "Enter a custom destination"
                finally:
                    if file_handle:
                        file_handle.close()
            else:
                logger.warning("Failed to load destinations, using defaults")
                self.destinations = default_destinations
                self.destination_descriptions = default_descriptions
    
    def save_destinations(self):
        """Save destinations list to CSV file."""
        dest_file = os.path.join(self.config_dir, CSV_DESTINATIONS)
        try:
            with open(dest_file, 'w', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                writer.writerow(["destination", "description"])
                for dest in self.destinations:
                    desc = self.destination_descriptions.get(dest, "")
                    writer.writerow([dest, desc])
        except Exception as e:
            logger.error("Error saving destinations: %s", e)
    
    def load_applications(self, use_smdb=False):
        """
        Load available applications from a CSV file.

        Args:
            use_smdb: If True, load from SMDB format; otherwise baseline format.
        """
        self.use_smdb_applications = use_smdb
        
        # Delegate to application_loader service
        data = _load_apps(self.config_dir, use_smdb=use_smdb)
        
        # Copy loaded data to instance attributes for backwards compatibility
        self.applications = data.applications
        self.application_descriptions = data.descriptions
        self.application_types = data.types
        self.application_type_options = data.type_options
        self.application_versions = data.versions
        self.application_version_descriptions = data.version_descriptions
        self.application_version_types = data.version_types
        self.application_version_ids = data.version_ids
        self.application_version_boost_ids = data.version_boost_ids
        self.application_workflows = data.workflows
        self.application_version_workflows = data.version_workflows
        self.application_version_seq_recipes = data.version_seq_recipes
        self.application_version_analysis_recipes = data.version_analysis_recipes
        
        # Save defaults if baseline file doesn't exist
        if not use_smdb and not os.path.exists(
            os.path.join(self.config_dir, 'baseline_applications.csv')
        ):
            self.save_applications()
    
    def save_applications(self):
        """Save applications list to CSV file (baseline format only)."""
        data = ApplicationData()
        data.applications = self.applications
        data.descriptions = self.application_descriptions
        _save_apps(self.config_dir, data)

    def has_smdb_applications(self):
        """Return True if the SMDB-format applications.csv exists."""
        return _has_smdb(self.config_dir)

    def get_smdb_csv_path(self):
        """Return the full path where the SMDB applications.csv should be written."""
        return _get_smdb_path(self.config_dir)
    
    def load_barcodes(self):
        """Load barcode sequences from CSV file."""
        self.barcodes = _load_barcodes(self.config_dir)
    
    def save_barcodes(self):
        """Save barcode sequences to CSV file."""
        _save_barcodes(self.config_dir, self.barcodes)
    
    def load_internal_barcodes(self):
        """Load internal barcode mappings from CSV file if available."""
        (
            self.barcodes_internal,
            self.z_to_ug,
            self.ug_to_z,
            self.internal_barcodes_available,
        ) = _load_internal(self.config_dir)
    
    def get_active_barcodes(self):
        """Return the currently active barcode dictionary based on mode."""
        if self.internal_mode and self.internal_barcodes_available:
            return self.barcodes_internal
        return self.barcodes
