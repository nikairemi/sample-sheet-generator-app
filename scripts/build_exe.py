"""
Build a standalone application for Sample Sheet Generator
Run this script to create an executable that can run without Python installed.
Supports Windows (.exe) and macOS (.app).
"""

import os
import sys
import subprocess
import platform

def build_exe():
    """Build the executable using PyInstaller"""
    
    is_mac = platform.system() == "Darwin"
    is_windows = platform.system() == "Windows"
    platform_name = "macOS" if is_mac else "Windows"
    
    print("=" * 60)
    print(f"Building Sample Sheet Generator ({platform_name})")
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
    
    # Full path to sample_sheet_generator
    source_path = os.path.join(project_dir, "sample_sheet_generator")
    run_py_path = os.path.join(project_dir, "run.py")
    
    # PyInstaller command (cross-platform)
    cmd = [
        "pyinstaller",
        "--onedir",                     # Create a folder with all files
        "--windowed",                   # No console window (works on both Windows and macOS)
        "--name", "Sample Sheet Generator",
        "--add-data", f"{source_path}{os.pathsep}sample_sheet_generator",
        "--hidden-import", "tkinter",
        "--hidden-import", "sample_sheet_generator.app",
        "--hidden-import", "sample_sheet_generator.data_manager",
        "--distpath", dist_path,        # Output folder for executables
        "--workpath", build_path,       # Build folder
        "--specpath", project_dir,      # Spec file location
        run_py_path
    ]
    
    # Add platform-specific options
    if is_mac:
        cmd.insert(-1, "--osx-bundle-identifier")
        cmd.insert(-1, "com.samplesheetgenerator.app")
    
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
        
        if is_mac:
            app_path = os.path.join(output_folder, "Sample Sheet Generator.app")
            print("Application bundle:")
            print(f"  {app_path}")
            print()
            print("To distribute: Copy 'Sample Sheet Generator.app' to any Mac")
            print("and double-click to run! You can also drag it to /Applications.")
        else:
            exe_path = os.path.join(output_folder, "Sample Sheet Generator", "Sample Sheet Generator.exe")
            print("Executable location:")
            print(f"  {exe_path}")
            print()
            print("To distribute: Copy the entire 'Sample Sheet Generator' folder")
            print("to any Windows PC and double-click the .exe to run!")
        
        print()
        
        # Clean up temporary build folder
        import shutil
        if os.path.exists(build_path):
            shutil.rmtree(build_path)
            print("[OK] Cleaned up temporary build files")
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
