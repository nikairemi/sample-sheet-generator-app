"""
Build a standalone executable for Sample Sheet Generator
Run this script to create a .exe file that can run without Python installed
"""

import os
import sys
import subprocess

def build_exe():
    """Build the executable using PyInstaller"""
    
    print("=" * 60)
    print("Building Sample Sheet Generator Executable")
    print("=" * 60)
    print()
    
    # Check if PyInstaller is installed
    try:
        import PyInstaller
        print("[OK] PyInstaller found")
    except ImportError:
        print("[!] PyInstaller not found")
        print("\nInstalling PyInstaller...")
        subprocess.run([sys.executable, "-m", "pip", "install", "pyinstaller"], check=True)
        print("[OK] PyInstaller installed")
    
    print()
    print("Building executable... This may take a few minutes.")
    print()
    
    # Get the current directory
    current_dir = os.path.dirname(os.path.abspath(__file__))
    project_dir = os.path.dirname(current_dir)  # Go up one level from scripts/
    
    # Create the output folder
    output_folder = os.path.join(project_dir, "Sample Sheet Generator")
    
    # Use the output folder directly as the dist path
    dist_path = output_folder
    build_path = os.path.join(project_dir, "_build_temp")
    spec_path = os.path.join(project_dir, "Sample Sheet Generator.spec")
    
    # Full path to sample_sheet_generator
    source_path = os.path.join(project_dir, "sample_sheet_generator")
    run_py_path = os.path.join(project_dir, "run.py")
    
    # PyInstaller command
    cmd = [
        "pyinstaller",
        "--onedir",                     # Create a folder with all files
        "--windowed",                   # No console window
        "--name", "Sample Sheet Generator",
        "--icon", "NONE",               # Add your icon file here if you have one
        "--add-data", f"{source_path}{os.pathsep}sample_sheet_generator",
        "--hidden-import", "tkinter",
        "--hidden-import", "sample_sheet_generator.app",
        "--hidden-import", "sample_sheet_generator.data_manager",
        "--distpath", dist_path,        # Output folder for executables
        "--workpath", build_path,       # Build folder
        "--specpath", project_dir,      # Spec file location
        run_py_path
    ]
    
    try:
        subprocess.run(cmd, check=True, cwd=project_dir)
        print()
        print("=" * 60)
        print("[SUCCESS] BUILD COMPLETED!")
        print("=" * 60)
        print()
        print("Your application folder:")
        print(f"  {output_folder}")
        print()
        print("Executable location:")
        print(f"  {os.path.join(output_folder, 'Sample Sheet Generator', 'Sample Sheet Generator.exe')}")
        print()
        print("To distribute: Copy the entire 'Sample Sheet Generator' folder")
        print("to any Windows PC and double-click the .exe to run!")
        print()
        
        # Clean up temporary build folder
        import shutil
        if os.path.exists(build_path):
            shutil.rmtree(build_path)
            print(f"[OK] Cleaned up temporary build files")
            print()
    except subprocess.CalledProcessError as e:
        print()
        print("=" * 60)
        print("[ERROR] BUILD FAILED")
        print("=" * 60)
        print(f"\nError: {e}")
        return False
    
    return True

if __name__ == "__main__":
    success = build_exe()
    
    if not success:
        input("\nPress Enter to exit...")
        sys.exit(1)
    
    input("\nPress Enter to exit...")
