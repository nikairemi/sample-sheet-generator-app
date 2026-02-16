"""
Setup script for Sample Sheet Generator package.
Allows installation via pip install .
"""

from setuptools import setup, find_packages
import os

# Read README for long description
readme_path = os.path.join(os.path.dirname(__file__), 'README.md')
if os.path.exists(readme_path):
    with open(readme_path, 'r', encoding='utf-8') as f:
        long_description = f.read()
else:
    long_description = "Ultima UG100 Sample Sheet Generator - A GUI application for generating sample sheets."

setup(
    name="sample-sheet-generator",
    version="1.0.1",
    author="Nika Iremadze",
    author_email="",
    description="A GUI application for generating Ultima UG100 sample sheets",
    long_description=long_description,
    long_description_content_type="text/markdown",
    url="",
    packages=find_packages(),
    classifiers=[
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.6",
        "Programming Language :: Python :: 3.7",
        "Programming Language :: Python :: 3.8",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "License :: OSI Approved :: MIT License",
        "Operating System :: OS Independent",
        "Development Status :: 4 - Beta",
        "Intended Audience :: Science/Research",
        "Topic :: Scientific/Engineering :: Bio-Informatics",
    ],
    python_requires='>=3.6',
    install_requires=[
        # tkinter is included with Python standard library
    ],
    entry_points={
        'console_scripts': [
            'ssgen=sample_sheet_generator.__main__:main',
        ],
        'gui_scripts': [
            'ssgen-gui=sample_sheet_generator.__main__:main',
        ],
    },
    package_data={
        'sample_sheet_generator': ['config/*.csv'],  
    },
    include_package_data=True,
    zip_safe=False,
)
