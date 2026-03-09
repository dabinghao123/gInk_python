"""
gInk PyQt5 — Entry Point
==========================
A Python/PyQt5 reimplementation of the gInk on-screen annotation tool.
Original C# project: https://github.com/geovens/gInk

Usage
-----
    pip install PyQt5 keyboard
    python main.py

Keyboard shortcuts (defaults)
------------------------------
    Ctrl+Alt+G   Toggle drawing on/off
    Ctrl+Z       Undo last stroke
    ESC          Exit drawing (toolbar button)
"""

import sys
import os
import traceback


def _check_dependencies():
    missing = []
    try:
        import PyQt5
    except ImportError:
        missing.append("PyQt5")
    if missing:
        print(f"[gInk] 缺少依赖包，请安装: pip install {' '.join(missing)}")
        sys.exit(1)


def main():
    _check_dependencies()

    from PyQt5.QtWidgets import QApplication
    from PyQt5.QtCore import Qt
    from PyQt5.QtGui import QFont

    # Enable HiDPI scaling
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)

    app = QApplication(sys.argv)
    app.setApplicationName("gInk")
    app.setApplicationVersion("1.0.0")
    app.setOrganizationName("gInk PyQt5")

    # Don't quit when last window closes (tray app)
    app.setQuitOnLastWindowClosed(False)

    # Default font
    font = QFont("Microsoft YaHei UI", 10)
    font.setHintingPreference(QFont.PreferFullHinting)
    app.setFont(font)

    # Start controller
    from app_controller import AppController
    controller = AppController(app)

    # Show startup notification
    from PyQt5.QtWidgets import QSystemTrayIcon
    controller._tray.showMessage(
        "gInk 已启动",
        "点击托盘图标或按 Ctrl+Alt+G 开始在屏幕上绘图",
        QSystemTrayIcon.Information,
        2500
    )

    sys.exit(app.exec_())


if __name__ == "__main__":
    try:
        main()
    except Exception:
        with open("crash.txt", "w", encoding="utf-8") as f:
            f.write(traceback.format_exc())
        print("[gInk] 程序崩溃，错误信息已保存到 crash.txt")
        traceback.print_exc()
        sys.exit(1)
