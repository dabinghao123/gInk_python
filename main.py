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

from __future__ import annotations

import sys
import traceback
from typing import TYPE_CHECKING, List

if TYPE_CHECKING:
    from PyQt5.QtWidgets import QApplication


def _check_dependencies() -> None:
    """Check and report missing dependencies."""
    missing: List[str] = []
    
    try:
        import PyQt5  # noqa: F401
    except ImportError:
        missing.append("PyQt5")
    
    if missing:
        print(f"[gInk] 缺少依赖包，请安装：pip install {' '.join(missing)}")
        sys.exit(1)


def _setup_application() -> "QApplication":
    """Initialize and configure the Qt application."""
    from PyQt5.QtWidgets import QApplication
    from PyQt5.QtCore import Qt
    from PyQt5.QtGui import QFont
    
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
    
    app = QApplication(sys.argv)
    app.setApplicationName("gInk")
    app.setApplicationVersion("1.0.0")
    app.setOrganizationName("gInk PyQt5")
    app.setQuitOnLastWindowClosed(False)
    
    font = QFont("Microsoft YaHei UI", 10)
    font.setHintingPreference(QFont.PreferFullHinting)
    app.setFont(font)
    
    return app


def main() -> int:
    """Main entry point."""
    _check_dependencies()
    app = _setup_application()
    
    from app_controller import AppController
    controller = AppController(app)
    
    from PyQt5.QtWidgets import QSystemTrayIcon
    controller.tray.showMessage(
        "gInk 已启动",
        "点击托盘图标或按 Ctrl+Alt+G 开始在屏幕上绘图",
        QSystemTrayIcon.Information,
        2500
    )
    
    return app.exec_()


if __name__ == "__main__":
    try:
        exit_code = main()
        sys.exit(exit_code)
    except Exception:
        with open("crash.txt", "w", encoding="utf-8") as f:
            f.write(traceback.format_exc())
        print("[gInk] 程序崩溃，错误信息已保存到 crash.txt")
        traceback.print_exc()
        sys.exit(1)
