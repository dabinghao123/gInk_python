#!/bin/bash
# Build gInk for macOS

set -e

echo "[gInk] 开始构建 macOS 版本..."

# Check if running on macOS
if [[ "$OSTYPE" != "darwin"* ]]; then
    echo "[gInk] 错误: 此脚本只能在 macOS 上运行"
    exit 1
fi

# Clean previous builds
echo "[gInk] 清理旧构建文件..."
rm -rf build dist __pycache__ *.spec

# Install dependencies
echo "[gInk] 安装依赖..."
pip install PyQt5 pyinstaller

# Build app bundle
echo "[gInk] 构建 .app 包..."
pyinstaller \
    --name="gInk" \
    --windowed \
    --onefile \
    --clean \
    --noconfirm \
    --add-data="config.ini:." \
    --add-data="README.md:." \
    --osx-bundle-identifier="com.gink.app" \
    --target-arch="universal2" \
    main.py

# Check build result
if [ -d "dist/gInk.app" ]; then
    echo "[gInk] 构建成功!"
    echo "[gInk] 应用位置: dist/gInk.app"
    
    # Show app bundle info
    echo "[gInk] 应用信息:"
    ls -lh dist/gInk.app/Contents/MacOS/
    
    # Optional: Create DMG
    if command -v create-dmg &> /dev/null; then
        echo "[gInk] 创建 DMG 安装包..."
        create-dmg \
            --volname "gInk Installer" \
            --window-pos 200 120 \
            --window-size 600 400 \
            --icon-size 100 \
            --app-drop-link 450 185 \
            --icon "gInk.app" 150 185 \
            "dist/gInk-1.0.0.dmg" \
            "dist/gInk.app"
        echo "[gInk] DMG 创建成功: dist/gInk-1.0.0.dmg"
    else
        echo "[gInk] 提示: 安装 create-dmg 可以创建 DMG 安装包"
        echo "  brew install create-dmg"
    fi
else
    echo "[gInk] 构建失败"
    exit 1
fi

echo "[gInk] 完成!"
