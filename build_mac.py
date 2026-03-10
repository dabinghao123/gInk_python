"""
Build script for gInk PyQt5 on macOS
Generates a standalone macOS .app bundle using py2app or PyInstaller
"""
import os
import sys
import shutil

# Check platform
if sys.platform != "darwin":
    print("[gInk] 警告: 当前不是 macOS 系统，此脚本仅适用于 macOS")
    sys.exit(1)

def check_dependencies():
    """Check if required build tools are installed."""
    try:
        import PyQt5
        print("[gInk] PyQt5 已安装")
    except ImportError:
        print("[gInk] 错误: 请先安装 PyQt5: pip install PyQt5")
        sys.exit(1)

def build_with_py2app():
    """Build using py2app (recommended for macOS)."""
    try:
        import py2app
    except ImportError:
        print("[gInk] 正在安装 py2app...")
        os.system("pip install py2app")
    
    # Create setup.py for py2app
    setup_content = '''
from setuptools import setup

APP = ['main.py']
DATA_FILES = ['config.ini', 'README.md']
OPTIONS = {
    'argv_emulation': True,
    'packages': ['PyQt5', 'models', 'config_manager', 'drawing_canvas', 'toolbar', 'options_dialog', 'app_controller'],
    'includes': ['sip'],
    'excludes': ['keyboard'],  # Optional on macOS
    'plist': {
        'CFBundleName': 'gInk',
        'CFBundleShortVersionString': '1.0.0',
        'CFBundleVersion': '1.0.0',
        'CFBundleIdentifier': 'com.gink.app',
        'LSMinimumSystemVersion': '10.12',
        'NSHighResolutionCapable': True,
        'LSBackgroundOnly': False,
        'CFBundleDocumentTypes': [],
    },
    'iconfile': 'icon.icns' if os.path.exists('icon.icns') else None,
}

setup(
    app=APP,
    data_files=DATA_FILES,
    options={'py2app': OPTIONS},
    setup_requires=['py2app'],
)
'''
    with open('setup_py2app.py', 'w') as f:
        f.write(setup_content)
    
    print("[gInk] 使用 py2app 构建 .app 包...")
    os.system("python setup_py2app.py py2app")
    
    if os.path.exists('dist/gInk.app'):
        print("[gInk] 构建成功: dist/gInk.app")
        # Create DMG
        create_dmg()
    else:
        print("[gInk] 构建失败")

def build_with_pyinstaller():
    """Build using PyInstaller."""
    try:
        import PyInstaller
    except ImportError:
        print("[gInk] 正在安装 PyInstaller...")
        os.system("pip install pyinstaller")
    
    print("[gInk] 使用 PyInstaller 构建 .app 包...")
    
    cmd = [
        "pyinstaller",
        "--name=gInk",
        "--windowed",  # macOS .app bundle
        "--onefile",
        "--clean",
        "--noconfirm",
        "--add-data=config.ini:.",
        "--add-data=README.md:.",
        "--osx-bundle-identifier=com.gink.app",
        "--target-arch=x86_64",  # Intel Mac
        "main.py"
    ]
    
    if os.path.exists('icon.icns'):
        cmd.insert(-1, '--icon=icon.icns')
    
    os.system(' '.join(cmd))
    
    if os.path.exists('dist/gInk.app'):
        print("[gInk] 构建成功: dist/gInk.app")
        create_dmg()
    else:
        print("[gInk] 构建失败")

def create_dmg():
    """Create DMG installer (optional)."""
    print("[gInk] 创建 DMG 安装包...")
    
    # Check if create-dmg is installed
    if os.system("which create-dmg") == 0:
        os.system(f"""
            create-dmg \
                --volname "gInk Installer" \
                --window-pos 200 120 \
                --window-size 600 400 \
                --icon-size 100 \
                --app-drop-link 450 185 \
                --icon "gInk.app" 150 185 \
                "dist/gInk-1.0.0.dmg" \
                "dist/gInk.app"
        """)
        print("[gInk] DMG 创建成功: dist/gInk-1.0.0.dmg")
    else:
        print("[gInk] 跳过 DMG 创建 (未安装 create-dmg)")
        print("[gInk] 可以手动安装: brew install create-dmg")

def clean():
    """Clean build artifacts."""
    dirs_to_remove = ['build', 'dist', '__pycache__', '.eggs', '*.egg-info']
    files_to_remove = ['setup_py2app.py']
    
    for d in dirs_to_remove:
        if os.path.exists(d):
            shutil.rmtree(d)
            print(f"[gInk] 移除 {d}")
    
    for f in files_to_remove:
        if os.path.exists(f):
            os.remove(f)
            print(f"[gInk] 移除 {f}")

def main():
    import argparse
    parser = argparse.ArgumentParser(description='Build gInk for macOS')
    parser.add_argument('--clean', action='store_true', help='Clean build files')
    parser.add_argument('--pyinstaller', action='store_true', help='Use PyInstaller (default)')
    parser.add_argument('--py2app', action='store_true', help='Use py2app')
    args = parser.parse_args()
    
    if args.clean:
        clean()
        return
    
    check_dependencies()
    
    if args.py2app:
        build_with_py2app()
    else:
        build_with_pyinstaller()

if __name__ == '__main__':
    main()
