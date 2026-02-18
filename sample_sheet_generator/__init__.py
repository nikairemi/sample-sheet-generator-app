"""
Ultima UG100 Sample Sheet Generator
====================================
A GUI application for generating sample sheets for sequencing on the Ultima UG100.

Author: Nika Iremadze
Date: February 15, 2026
"""

__version__ = "1.3.1.1"
__author__ = "Nika Iremadze"

from .data_manager import DataManager
from .app import SampleSheetGenerator

__all__ = ['DataManager', 'SampleSheetGenerator']
