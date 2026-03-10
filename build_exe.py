"""
Build script for gInk PyQt5
Generates a standalone Windows executable using PyInstaller
"""
import os
import sys
import shutil
import subprocess


def main():
    # Get project root
    project_root = os.path.dirname(os.path.abspath(__file__))
    os.chdir(project_root)

    # Clean previous builds
    for folder in ['build', 'dist']:
        if os.path.exists(folder):
            print(f"Removing {folder}/...")
            shutil.rmtree(folder)

    # PyInstaller arguments (use python -m pyinstaller)
    args = [
        sys.executable, '-m', 'PyInstaller',
        '--name=gInk',
        '--windowed',  # No console window
        '--onefile',   # Single executable file
        '--clean',
        '--noconfirm',
        # Add all Python files as hidden imports
        '--hidden-import=PyQt5.sip',
        '--hidden-import=PyQt5.QtCore',
        '--hidden-import=PyQt5.QtGui',
        '--hidden-import=PyQt5.QtWidgets',
        # Include data files
        '--add-data=config.ini;.',
        # Main script
        'main.py'
    ]

    print("Building executable...")
    print(f"Command: {' '.join(args)}")

    result = subprocess.run(args, capture_output=False)

    if result.returncode == 0:
        print("\n✓ Build successful!")
        print(f"Executable location: {os.path.join(project_root, 'dist', 'gInk.exe')}")

        # Copy config.ini to dist folder
        if os.path.exists('config.ini'):
            shutil.copy('config.ini', 'dist/')
            print("✓ Config file copied to dist/")
    else:
        print("\n✗ Build failed!")
        sys.exit(1)


if __name__ == '__main__':
    main()
