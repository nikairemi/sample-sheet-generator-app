"""
Ultima UG100 Sample Sheet Generator
====================================
A GUI application for generating sample sheets for sequencing on the Ultima UG100.

Author: Nika Iremadze
Date: February 20, 2026
"""

__version__ = "1.5.3"
__author__ = "Nika Iremadze"

from .data_manager import DataManager
from .app import SampleSheetGenerator

__all__ = ['DataManager', 'SampleSheetGenerator']
