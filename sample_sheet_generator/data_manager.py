"""
Data Manager Module
===================
Handles loading and managing external data from CSV files.
This includes applications list, destinations, and barcode sequences.

Author: Nika Iremadze
Date: February 15, 2026
"""

import csv
import logging
import os
import re

from .constants import (
    CSV_BASELINE_APPS, CSV_SMDB_APPS, CSV_BARCODES, CSV_INTERNAL_BARCODES,
    CSV_DESTINATIONS, CUSTOM_APPLICATION,
)

logger = logging.getLogger(__name__)


class DataManager:
    """
    Handles loading and managing external data from CSV files.
    This includes applications list and barcode sequences.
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
        self.applications = []
        self.application_descriptions = {}  # Format: {application_name: description}
        self.application_types = {}  # Format: {application_name: application_type}
        self.application_type_options = []  # List of all unique application_type values
        self.application_versions = {}  # Format: {application_name: [version, ...]}  (SMDB only)
        self.application_version_descriptions = {}  # Format: {(app_name, version): description}  (SMDB only)
        self.application_version_types = {}  # Format: {(app_name, version): application_type}  (SMDB only)
        self.destinations = []  # List of destination options
        self.destination_descriptions = {}  # Format: {destination: description}
        self.barcodes = {}  # Format: {barcode_num: sequence}
        
        # Internal barcode mappings
        self.barcodes_internal = {}  # Format: {UG_ID: sequence}
        self.z_to_ug = {}  # Format: {Z_barcode: UG_ID}
        self.ug_to_z = {}  # Format: {UG_ID: Z_barcode}
        self.internal_barcodes_available = False
        self.internal_mode = False  # Track if internal barcode mode is active
        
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
    
    @staticmethod
    def _sanitize_text(text):
        """
        Clean corrupted Unicode characters from text loaded from external sources.
        Removes U+FFFD replacement characters and other common encoding artifacts.
        
        Args:
            text: String to sanitize
            
        Returns:
            Cleaned string
        """
        if not text:
            return text
        # Remove U+FFFD (replacement character) - appears as garbled symbols
        text = text.replace('\ufffd', '')
        # Remove other common Unicode corruption artifacts
        text = re.sub(r'[\ufffe\uffff]', '', text)
        # Clean up any resulting double spaces
        text = re.sub(r'  +', ' ', text)
        return text.strip()
    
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
            use_smdb: If True, load from the SMDB-format ``applications.csv``
                      (columns: ``Application Name``, ``Param - Analysis - Applicationtype``, …).
                      If False (default), load from the baseline CSV
                      ``baseline_applications.csv`` (columns: ``application_name``,
                      ``description``, ``application_type``).
        """
        self.use_smdb_applications = use_smdb

        if use_smdb:
            apps_file = os.path.join(self.config_dir, CSV_SMDB_APPS)
        else:
            apps_file = os.path.join(self.config_dir, CSV_BASELINE_APPS)

        # Default values (used when no file is present)
        default_applications = [
            "R-AMP Unprocessed CRAM",
            "Scale ScalePlex",
            "WGS_RapidAmp_1.10.0.0",
            "Custom (Enter manually)"
        ]
        default_descriptions = {
            "R-AMP Unprocessed CRAM": "Rapid amplification workflow for unprocessed CRAM files",
            "Scale ScalePlex": "ScalePlex library preparation workflow",
            "WGS_RapidAmp_1.10.0.0": "Whole genome sequencing with RapidAmp v1.10",
            "Custom (Enter manually)": "Enter a custom application name"
        }

        if not os.path.exists(apps_file):
            if use_smdb:
                # No SMDB file yet – tell the caller
                logger.info("SMDB applications file not found: %s", apps_file)
                self.applications = default_applications
                self.application_descriptions = default_descriptions
                self.application_types = {}
                self.application_type_options = []
            else:
                self.applications = default_applications
                self.application_descriptions = default_descriptions
                self.save_applications()
            return

        # Load from file
        success, reader, file_handle = self._load_csv_with_encoding(apps_file)
        if not (success and reader):
            logger.warning("Failed to load applications, using defaults")
            self.applications = default_applications
            self.application_descriptions = default_descriptions
            return

        try:
            self.applications = []
            self.application_descriptions = {}
            self.application_types = {}
            self.application_versions = {}
            self.application_version_descriptions = {}
            self.application_version_types = {}
            application_type_set = set()

            if use_smdb:
                # SMDB format: "Application Name" column, no description,
                # "Param - Analysis - Applicationtype" for the type.
                seen_names = set()
                for row in reader:
                    app_name = self._sanitize_text(row.get('Application Name', '').strip())
                    if not app_name:
                        continue

                    # Collect version even for duplicate app names
                    version = row.get('Version', '').strip()
                    if version:
                        self.application_versions.setdefault(app_name, []).append(version)

                    # Build description from recipe and barcode fields
                    seq_recipe = self._sanitize_text(
                        row.get('Param - Seq - V - Customrecipe', '').strip())
                    analysis_recipe = self._sanitize_text(
                        row.get('Param - Analysis - Customrecipe', '').strip())
                    barcode_schema = self._sanitize_text(
                        row.get('Param - Analysis - Barcodeschema', '').strip())
                    desc_parts = []
                    
                    # For version 1.9.0.0, if Customrecipe is blank, use Recipe field instead
                    if not seq_recipe and version == "1.9.0.0":
                        seq_recipe = self._sanitize_text(
                            row.get('Param - Seq - V - Recipe', '').strip())
                    
                    if seq_recipe:
                        desc_parts.append(f"Sequencing Recipe: {seq_recipe}")
                    
                    if analysis_recipe:
                        desc_parts.append(f"Analysis Recipe: {analysis_recipe}")
                    if barcode_schema:
                        desc_parts.append(f"Barcode Schema: {barcode_schema}")
                    if desc_parts and version:
                        self.application_version_descriptions[(app_name, version)] = '. '.join(desc_parts)

                    # Store version-specific application_type
                    app_type = self._sanitize_text(row.get('Param - Analysis - Applicationtype', '').strip())
                    if app_type and version:
                        self.application_version_types[(app_name, version)] = app_type
                        application_type_set.add(app_type)

                    if app_name in seen_names:
                        continue
                    seen_names.add(app_name)
                    self.applications.append(app_name)

                    # Set default description (first/newest version)
                    if desc_parts:
                        self.application_descriptions[app_name] = '. '.join(desc_parts)

                    # Set default application_type (first/newest version)
                    if app_type:
                        self.application_types[app_name] = app_type
            else:
                # Baseline format: application_name, description, application_type
                for row in reader:
                    app_name = self._sanitize_text(row.get('application_name', '').strip())
                    if not app_name:
                        continue
                    self.applications.append(app_name)

                    desc = self._sanitize_text(row.get('description', '').strip())
                    if desc:
                        self.application_descriptions[app_name] = desc

                    app_type = self._sanitize_text(row.get('application_type', '').strip())
                    if app_type:
                        self.application_types[app_name] = app_type
                        application_type_set.add(app_type)

            self.application_type_options = sorted(list(application_type_set))

            # Ensure Custom option exists
            if "Custom (Enter manually)" not in self.applications:
                self.applications.append("Custom (Enter manually)")
                self.application_descriptions["Custom (Enter manually)"] = "Enter a custom application name"
        finally:
            if file_handle:
                file_handle.close()
    
    def save_applications(self):
        """Save applications list to CSV file (baseline format only)."""
        apps_file = os.path.join(self.config_dir, "baseline_applications.csv")
        try:
            with open(apps_file, 'w', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                writer.writerow(["application_name", "description"])
                for app in self.applications:
                    desc = self.application_descriptions.get(app, "")
                    writer.writerow([app, desc])
        except Exception as e:
            logger.error("Error saving applications: %s", e)

    def has_smdb_applications(self):
        """Return True if the SMDB-format applications.csv exists."""
        return os.path.exists(os.path.join(self.config_dir, CSV_SMDB_APPS))

    def get_smdb_csv_path(self):
        """Return the full path where the SMDB applications.csv should be written."""
        return os.path.join(self.config_dir, CSV_SMDB_APPS)
    
    def load_barcodes(self):
        """Load barcode sequences from CSV file."""
        barcodes_file = os.path.join(self.config_dir, CSV_BARCODES)
        
        # Default barcodes
        default_barcodes = {
            "Z0145": "CATGCTATAGCAATGAT",
            "Z0146": "CATCTGCACATGGCGAT",
            "Z0147": "CGCTGCATGAAGATGAT",
            "Z0148": "CTATTCAGATGCATGAT",
            "Z0149": "CTCGCGCAATGCGAT",
            "Z0150": "CGCGCAGATGGCATGAT",
            "Z0151": "CAGTGAATCATCGAT",
            "QSR-1-SCALEPLEX": "CACATCACA",
            "QSR-2-SCALEPLEX": "CTGCAGTGA",
            "Custom": ""  # Allow custom barcode entry
        }
        
        # If file doesn't exist, create with default barcodes
        if not os.path.exists(barcodes_file):
            self.barcodes = default_barcodes
            self.save_barcodes()
        else:
            # Load from file
            try:
                with open(barcodes_file, 'r', newline='', encoding='utf-8') as f:
                    reader = csv.reader(f)
                    next(reader, None)  # Skip header
                    self.barcodes = {row[0]: row[1] for row in reader if len(row) >= 2}
                    logger.info("Loaded %d barcodes from file", len(self.barcodes))
            except Exception as e:
                logger.warning("Error loading barcodes: %s. Using defaults.", e)
                self.barcodes = default_barcodes
    
    def save_barcodes(self):
        """Save barcode sequences to CSV file."""
        barcodes_file = os.path.join(self.config_dir, CSV_BARCODES)
        try:
            with open(barcodes_file, 'w', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                writer.writerow(["Index_Barcode_Num", "Index_Barcode_Sequence"])
                for barcode_num, sequence in self.barcodes.items():
                    writer.writerow([barcode_num, sequence])
        except Exception as e:
            logger.error("Error saving barcodes: %s", e)
    
    def load_internal_barcodes(self):
        """Load internal barcode mappings from CSV file if available."""
        internal_barcodes_file = os.path.join(self.config_dir, CSV_INTERNAL_BARCODES)
        
        if not os.path.exists(internal_barcodes_file):
            logger.info("Internal barcodes file not found. Internal barcode mode disabled.")
            self.internal_barcodes_available = False
            return
        
        try:
            with open(internal_barcodes_file, 'r', newline='', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                for row in reader:
                    ug_id = row.get('UG', '').strip()
                    z_barcode = row.get('Index_Barcode_Num', '').strip()
                    sequence = row.get('Index_Barcode_Sequence', '').strip()
                    
                    if not ug_id or not sequence:
                        continue
                    
                    # Store UG barcode and sequence
                    self.barcodes_internal[ug_id] = sequence
                    
                    # Create bidirectional mapping if Z barcode exists
                    if z_barcode:
                        self.z_to_ug[z_barcode] = ug_id
                        self.ug_to_z[ug_id] = z_barcode
            
            self.internal_barcodes_available = True
            logger.info("Loaded %d internal barcodes (%d with Z mappings)", 
                       len(self.barcodes_internal), len(self.z_to_ug))
        except Exception as e:
            logger.warning("Error loading internal barcodes: %s. Internal barcode mode disabled.", e)
            self.internal_barcodes_available = False
    
    def get_active_barcodes(self):
        """Return the currently active barcode dictionary based on mode."""
        if self.internal_mode and self.internal_barcodes_available:
            return self.barcodes_internal
        return self.barcodes
