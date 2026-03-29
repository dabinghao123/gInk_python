"""
gInk PyQt5 - App Controller (Root)
The central orchestrator. Mirrors gInk's `Root` class.

Responsibilities:
  - System tray icon and menu
  - Global hotkey registration
  - Lifecycle: activate drawing / deactivate drawing
  - Coordinate Toolbar ↔ DrawingCanvas
  - Configuration load/save
  - Snapshot capture
"""

from __future__ import annotations

import sys
import datetime
from typing import TYPE_CHECKING, List, Optional

from PyQt5.QtWidgets import (
    QApplication, QSystemTrayIcon, QMenu, QAction,
    QMessageBox, QFileDialog
)
from PyQt5.QtCore import Qt, QObject, pyqtSlot, QEvent
from PyQt5.QtGui import QIcon, QPixmap, QColor, QPainter, QFont

from models import AppSettings
from config_manager import load_settings, save_settings
from drawing_canvas import DrawingCanvas
from toolbar import Toolbar
from options_dialog import OptionsDialog

if TYPE_CHECKING:
    from PyQt5.QtGui import QKeyEvent

# Optional: keyboard library for global hotkeys
try:
    import keyboard as kb
    HAS_KEYBOARD = True
except ImportError:
    HAS_KEYBOARD = False


# Hotkey event IDs
HK_TOGGLE = 1
HK_UNDO = 2


class _HotkeyEvent(QEvent):
    """Custom QEvent for delivering hotkey signals cross-thread."""
    TYPE = QEvent.Type(QEvent.registerEventType())

    def __init__(self, hk_id: int):
        super().__init__(_HotkeyEvent.TYPE)
        self.hk_id = hk_id


class AppController(QObject):
    """
    Central application controller.

    State machine
    -------------
    idle       → active  : show canvas + toolbar
    active     → idle    : hide canvas + toolbar, save state
    """

    def __init__(self, app: QApplication):
        super().__init__()
        self._app = app
        self._active = False

        # Load settings
        self._settings = load_settings()

        # Build components
        self._canvas = DrawingCanvas(self._settings)
        self._toolbar = Toolbar(self._settings, parent=self._canvas)

        # System tray
        self._tray = QSystemTrayIcon()
        self._setup_tray()

        # Wire signals
        self._wire_signals()

        # Register hotkeys
        self._hotkey_handles: List = []
        self._register_hotkeys()

    @property
    def tray(self) -> QSystemTrayIcon:
        """Public access to system tray icon."""
        return self._tray

    @property
    def canvas(self) -> DrawingCanvas:
        """Public access to drawing canvas."""
        return self._canvas

    @property
    def toolbar(self) -> Toolbar:
        """Public access to toolbar."""
        return self._toolbar

    @property
    def settings(self) -> AppSettings:
        """Public access to application settings."""
        return self._settings

    @property
    def is_active(self) -> bool:
        """Check if drawing mode is currently active."""
        return self._active

    # ──────────────────────────────────────── tray ──────────────────────────

    def _setup_tray(self) -> None:
        """Initialize system tray icon and menu."""
        icon = self._make_tray_icon()
        self._tray.setIcon(icon)
        self._tray.setToolTip("gInk — 屏幕标注工具")

        menu = QMenu()
        menu.setStyleSheet("""
            QMenu {
                background: #1e1e2e;
                color: #cdd6f4;
                border: 1px solid #45475a;
                border-radius: 6px;
                padding: 4px;
            }
            QMenu::item { padding: 6px 20px; border-radius: 4px; }
            QMenu::item:selected { background: #45475a; }
            QMenu::separator { background: #45475a; height: 1px; margin: 4px; }
        """)

        act_toggle = QAction("✏  开始绘图", menu)
        act_toggle.triggered.connect(self.toggle)
        menu.addAction(act_toggle)

        menu.addSeparator()

        act_opts = QAction("⚙  设置", menu)
        act_opts.triggered.connect(self._show_options)
        menu.addAction(act_opts)

        act_about = QAction("ℹ  关于 gInk", menu)
        act_about.triggered.connect(self._show_about)
        menu.addAction(act_about)

        menu.addSeparator()

        act_quit = QAction("✕  退出", menu)
        act_quit.triggered.connect(self._quit)
        menu.addAction(act_quit)

        self._tray.setContextMenu(menu)
        self._tray.activated.connect(self._tray_activated)
        self._tray.show()

    def _make_tray_icon(self) -> QIcon:
        """Generate a simple pen icon programmatically."""
        pm = QPixmap(64, 64)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)

        # Circle background
        p.setBrush(QColor(90, 120, 220))
        p.setPen(Qt.NoPen)
        p.drawEllipse(4, 4, 56, 56)

        # "g" letter
        font = QFont("Arial", 30, QFont.Bold)
        p.setFont(font)
        p.setPen(QColor(255, 255, 255))
        p.drawText(pm.rect(), Qt.AlignCenter, "g")
        p.end()
        return QIcon(pm)

    def _tray_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        """Handle tray icon activation."""
        if reason == QSystemTrayIcon.Trigger:
            self.toggle()

    # ──────────────────────────────────────── signals ───────────────────────

    def _wire_signals(self) -> None:
        """Connect toolbar and canvas signals to controller handlers."""
        tb = self._toolbar

        tb.pen_selected.connect(self._on_pen_selected)
        tb.eraser_selected.connect(self._on_eraser_selected)
        tb.undo_requested.connect(self._canvas.undo)
        tb.redo_requested.connect(self._canvas.redo)
        tb.clear_requested.connect(self._canvas.clear_all)
        tb.snapshot_requested.connect(self._take_snapshot)
        tb.click_through_toggled.connect(self._on_click_through)
        tb.exit_requested.connect(self.deactivate)
        tb.options_requested.connect(self._show_options)

        self._canvas.strokes_changed.connect(self._on_strokes_changed)
        self._canvas.exit_requested.connect(self.deactivate)

    # ──────────────────────────────────────── hotkeys ───────────────────────

    def _register_hotkeys(self) -> None:
        """Register global keyboard shortcuts."""
        if not HAS_KEYBOARD:
            return
        
        self._unregister_hotkeys()
        try:
            h = kb.add_hotkey(
                self._settings.hotkey_toggle,
                lambda: self._app.postEvent(self, _HotkeyEvent(HK_TOGGLE)),
                suppress=False
            )
            self._hotkey_handles.append(h)

            h2 = kb.add_hotkey(
                self._settings.hotkey_undo,
                lambda: self._app.postEvent(self, _HotkeyEvent(HK_UNDO)),
                suppress=False
            )
            self._hotkey_handles.append(h2)

        except Exception as e:
            print(f"[gInk] 快捷键注册失败：{e}")

    def _unregister_hotkeys(self) -> None:
        """Unregister all global keyboard shortcuts."""
        if not HAS_KEYBOARD:
            return
        for h in self._hotkey_handles:
            try:
                kb.remove_hotkey(h)
            except Exception:
                pass
        self._hotkey_handles.clear()

    def event(self, e: QEvent) -> bool:
        """Handle custom events (including hotkey events)."""
        if isinstance(e, _HotkeyEvent):
            if e.hk_id == HK_TOGGLE:
                self.toggle()
            elif e.hk_id == HK_UNDO:
                self._canvas.undo()
            return True
        return super().event(e)

    # ──────────────────────────────────────── lifecycle ─────────────────────

    def toggle(self) -> None:
        """Toggle between active and idle states."""
        if self._active:
            self.deactivate()
        else:
            self.activate()

    def activate(self) -> None:
        """Show canvas and toolbar, enter drawing mode."""
        if self._active:
            return
        self._active = True

        # Show canvas first (parent window)
        self._canvas.showFullScreen()
        self._canvas.raise_()
        self._canvas.setFocus()

        # Show toolbar (child window, always above canvas)
        self._toolbar.show()
        self._toolbar.raise_()
        self._toolbar.activateWindow()

        # Select first pen by default
        if self._toolbar.active_pen_index < 0:
            self._toolbar.select_pen(0)

        self._tray.setToolTip("gInk — 正在绘图 (点击托盘图标退出)")

    def deactivate(self) -> None:
        """Hide canvas and toolbar, exit drawing mode."""
        if not self._active:
            return
        self._active = False

        self._canvas.hide()
        self._toolbar.hide()

        save_settings(self._settings)
        self._tray.setToolTip("gInk — 屏幕标注工具")

    # ──────────────────────────────────────── tool handlers ─────────────────

    @pyqtSlot(int)
    def _on_pen_selected(self, index: int) -> None:
        """Handle pen selection from toolbar."""
        pen = self._settings.pens[index]
        self._canvas.set_pen(pen)

    @pyqtSlot()
    def _on_eraser_selected(self) -> None:
        """Handle eraser selection from toolbar."""
        self._canvas.set_eraser()

    @pyqtSlot(bool)
    def _on_click_through(self, enabled: bool) -> None:
        """Handle click-through mode toggle."""
        self._canvas.set_click_through(enabled)

    @pyqtSlot()
    def _on_strokes_changed(self) -> None:
        """Update tray tooltip with stroke count."""
        n = len(self._canvas.strokes)
        if n and self._active:
            self._tray.setToolTip(f"gInk — {n} 笔画 | 点击托盘退出")

    # ──────────────────────────────────────── snapshot ──────────────────────

    @pyqtSlot()
    def _take_snapshot(self) -> None:
        """Capture annotated screen to file + clipboard."""
        try:
            # Check if snapshot folder is set, otherwise prompt user
            folder = self._settings.snapshot_folder
            if not folder:
                folder = QFileDialog.getExistingDirectory(
                    self._canvas,
                    "选择截图保存位置",
                    os.path.join(os.path.expanduser("~"), "Desktop"),
                    QFileDialog.ShowDirsOnly
                )
                if not folder:
                    self._tray.showMessage(
                        "截图取消",
                        "未选择保存位置",
                        QSystemTrayIcon.Information,
                        2000
                    )
                    return
                self._settings.snapshot_folder = folder
                save_settings(self._settings)
            
            # Grab the full screen
            screen = QApplication.primaryScreen()
            bg = screen.grabWindow(0)

            # Composite annotations on top
            painter = QPainter(bg)
            ann = self._canvas.snapshot()
            painter.drawPixmap(0, 0, ann)
            painter.end()

            # Copy to clipboard
            QApplication.clipboard().setPixmap(bg)

            # Save to file
            os.makedirs(folder, exist_ok=True)
            ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            path = os.path.join(folder, f"gInk_snapshot_{ts}.png")
            bg.save(path, "PNG")

            self._tray.showMessage(
                "截图已保存",
                f"已保存至:\n{path}\n（同时已复制到剪贴板）",
                QSystemTrayIcon.Information,
                3000
            )
        except Exception as e:
            import traceback as tb
            print(f"[gInk] 截图失败：{e}")
            tb.print_exc()
            self._tray.showMessage(
                "截图失败",
                f"错误：{str(e)}",
                QSystemTrayIcon.Warning,
                3000
            )

    # ──────────────────────────────────────── dialogs ───────────────────────

    def _show_options(self) -> None:
        """Show options dialog."""
        dlg = OptionsDialog(self._settings, parent=self._canvas)
        dlg.settings_applied.connect(self._on_settings_applied)
        dlg.exec_()

    @pyqtSlot(AppSettings)
    def _on_settings_applied(self, settings: AppSettings) -> None:
        """Handle settings changes from options dialog."""
        self._settings = settings
        save_settings(settings)
        self._canvas.settings = settings
        self._toolbar.settings = settings

        # Re-register hotkeys in case they changed
        self._register_hotkeys()

        # Rebuild toolbar pen buttons
        self._toolbar.refresh_pens()

    def _show_about(self) -> None:
        """Show about dialog."""
        QMessageBox.about(
            None,
            "关于 gInk (PyQt5 重构版)",
            "<b>gInk PyQt5</b><br><br>"
            "原项目：<a href='https://github.com/geovens/gInk'>"
            "github.com/geovens/gInk</a><br>"
            "原作者：Weizhi Nai (geovens)<br>"
            "Python/PyQt5 重构版<br><br>"
            "一款轻量屏幕标注工具。<br>"
            "点击系统托盘图标或按快捷键启动绘图。"
        )

    def _quit(self) -> None:
        """Quit application."""
        save_settings(self._settings)
        self._unregister_hotkeys()
        self._tray.hide()
        self._app.quit()
