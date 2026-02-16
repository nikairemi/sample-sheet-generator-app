#!/usr/bin/env python3
"""
Simple launcher for Sample Sheet Generator
Double-click this file to start the application
"""

import sys
import os

# Add the package to the path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Import and run the application
from sample_sheet_generator.app import main

if __name__ == "__main__":
    main()
