"""
Data Manager Module
===================
Handles loading and managing external data from CSV files.
This includes applications list, destinations, and barcode sequences.

Author: Nika Iremadze
Date: February 15, 2026
"""

import csv
import os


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
        self.destinations = []  # List of destination options
        self.destination_descriptions = {}  # Format: {destination: description}
        self.barcodes = {}  # Format: {barcode_num: sequence}
        
        # Create config directory if it doesn't exist
        if not os.path.exists(self.config_dir):
            os.makedirs(self.config_dir)
            print(f"Created config directory at: {os.path.abspath(self.config_dir)}")
        else:
            print(f"Using config directory: {os.path.abspath(self.config_dir)}")
        
        # Load data from CSV files
        self.load_destinations()
        self.load_applications()
        self.load_barcodes()
    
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
                print(f"Error loading {os.path.basename(filepath)} with {encoding}: {e}")
                break
        
        return False, None, None
    
    def load_destinations(self):
        """Load available destinations from CSV file."""
        dest_file = os.path.join(self.config_dir, "destinations.csv")
        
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
                print("Failed to load destinations, using defaults")
                self.destinations = default_destinations
                self.destination_descriptions = default_descriptions
    
    def save_destinations(self):
        """Save destinations list to CSV file."""
        dest_file = os.path.join(self.config_dir, "destinations.csv")
        try:
            with open(dest_file, 'w', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                writer.writerow(["destination", "description"])
                for dest in self.destinations:
                    desc = self.destination_descriptions.get(dest, "")
                    writer.writerow([dest, desc])
        except Exception as e:
            print(f"Error saving destinations: {e}")
    
    def load_applications(self):
        """Load available applications from CSV file."""
        apps_file = os.path.join(self.config_dir, "applications.csv")
        
        # Default values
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
        
        # If file doesn't exist, create with default values
        if not os.path.exists(apps_file):
            self.applications = default_applications
            self.application_descriptions = default_descriptions
            self.save_applications()
        else:
            # Load from file using helper method
            success, reader, file_handle = self._load_csv_with_encoding(apps_file)
            
            if success and reader:
                try:
                    self.applications = []
                    self.application_descriptions = {}
                    self.application_types = {}
                    application_type_set = set()
                    
                    for row in reader:
                        app_name = row.get('application_name', '').strip()
                        if not app_name:
                            continue
                        
                        self.applications.append(app_name)
                        
                        desc = row.get('description', '').strip()
                        if desc:
                            self.application_descriptions[app_name] = desc
                        
                        app_type = row.get('application_type', '').strip()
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
            else:
                print("Failed to load applications, using defaults")
                self.applications = default_applications
                self.application_descriptions = default_descriptions
    
    def save_applications(self):
        """Save applications list to CSV file."""
        apps_file = os.path.join(self.config_dir, "applications.csv")
        try:
            with open(apps_file, 'w', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                writer.writerow(["application_name", "description"])
                for app in self.applications:
                    desc = self.application_descriptions.get(app, "")
                    writer.writerow([app, desc])
        except Exception as e:
            print(f"Error saving applications: {e}")
    
    def load_barcodes(self):
        """Load barcode sequences from CSV file."""
        barcodes_file = os.path.join(self.config_dir, "barcodes.csv")
        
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
                    print(f"Loaded {len(self.barcodes)} barcodes from file")
            except Exception as e:
                print(f"Error loading barcodes: {e}. Using defaults.")
                self.barcodes = default_barcodes
    
    def save_barcodes(self):
        """Save barcode sequences to CSV file."""
        barcodes_file = os.path.join(self.config_dir, "barcodes.csv")
        try:
            with open(barcodes_file, 'w', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                writer.writerow(["Index_Barcode_Num", "Index_Barcode_Sequence"])
                for barcode_num, sequence in self.barcodes.items():
                    writer.writerow([barcode_num, sequence])
        except Exception as e:
            print(f"Error saving barcodes: {e}")
