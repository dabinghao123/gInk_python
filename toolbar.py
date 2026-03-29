"""
gInk PyQt5 - Toolbar
The floating, draggable toolbar that hosts pen/tool buttons.
Mirrors gInk's compact toolbar design philosophy.
"""

from __future__ import annotations

from typing import List, Optional

from PyQt5.QtWidgets import (
    QWidget, QHBoxLayout, QVBoxLayout, QPushButton,
    QLabel, QApplication
)
from PyQt5.QtCore import Qt, QPointF, QSize, pyqtSignal
from PyQt5.QtGui import QColor, QPainter, QBrush, QPen, QFont, QPixmap


from models import PenConfig, AppSettings


class PenButton(QPushButton):
    """A circular button representing one configured pen."""

    def __init__(self, pen: PenConfig, index: int, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.pen = pen
        self.index = index
        self._selected = False
        self.setFixedSize(36, 36)
        self.setToolTip(f"{pen.name}  (宽度：{pen.width:.0f}px)")
        self.setCursor(Qt.PointingHandCursor)
        self.setCheckable(True)

    def set_selected(self, selected: bool) -> None:
        """Set the selected state of the button."""
        self._selected = selected
        self.setChecked(selected)
        self.update()

    def paintEvent(self, event) -> None:
        """Paint the pen button with color and selection indicator."""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        w, h = self.width(), self.height()
        cx, cy = w / 2, h / 2
        r = min(w, h) / 2 - 3
        center = QPointF(cx, cy)

        # Outer ring (selection indicator)
        if self._selected:
            painter.setPen(QPen(QColor(255, 255, 255), 2.5))
            painter.setBrush(Qt.NoBrush)
            painter.drawEllipse(center, r + 2, r + 2)
        else:
            painter.setPen(QPen(QColor(60, 60, 60), 1))
            painter.setBrush(Qt.NoBrush)
            painter.drawEllipse(center, r + 1, r + 1)

        # Fill circle with pen color
        color = QColor(self.pen.color)
        color.setAlphaF(self.pen.opacity)
        painter.setBrush(QBrush(color))
        painter.setPen(Qt.NoPen)
        painter.drawEllipse(center, r, r)

        # Pen-width indicator dot in center
        dot_r = min(r * 0.35, self.pen.width / 2)
        is_dark = self._is_dark(color)
        dot_color = QColor(255, 255, 255, 200) if is_dark else QColor(0, 0, 0, 160)
        painter.setBrush(QBrush(dot_color))
        painter.drawEllipse(center, dot_r, dot_r)

        painter.end()

    @staticmethod
    def _is_dark(color: QColor) -> bool:
        """Check if a color is dark based on luminance."""
        luminance = 0.299 * color.red() + 0.587 * color.green() + 0.114 * color.blue()
        return luminance < 128


class ToolButton(QPushButton):
    """Generic icon tool button (eraser, undo, clear, snapshot, exit…)."""

    def __init__(self, icon_text: str, tooltip: str, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.icon_text = icon_text
        self.setFixedSize(32, 32)
        self.setToolTip(tooltip)
        self.setCursor(Qt.PointingHandCursor)
        self.setCheckable(False)
        self._selected = False

    def set_selected(self, v: bool) -> None:
        """Set the selected state of the button."""
        self._selected = v
        self.update()

    def paintEvent(self, event) -> None:
        """Paint the tool button with background and icon."""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        w, h = self.width(), self.height()

        # Background
        if self._selected or self.isDown():
            bg = QColor(90, 170, 255, 200)
        elif self.underMouse():
            bg = QColor(255, 255, 255, 50)
        else:
            bg = QColor(0, 0, 0, 0)

        painter.setBrush(QBrush(bg))
        painter.setPen(Qt.NoPen)
        painter.drawRoundedRect(2, 2, w - 4, h - 4, 6, 6)

        # Icon text (emoji / symbol)
        font = QFont("Segoe UI Emoji", 14)
        painter.setFont(font)
        painter.setPen(QColor(240, 240, 240))
        painter.drawText(self.rect(), Qt.AlignCenter, self.icon_text)

        painter.end()


class Toolbar(QWidget):
    """
    Compact, draggable floating toolbar.

    Signals
    -------
    pen_selected(index)     : user clicked a pen button
    eraser_selected()       : eraser button clicked
    undo_requested()
    redo_requested()
    clear_requested()
    snapshot_requested()
    click_through_toggled(bool)
    exit_requested()
    options_requested()
    """

    pen_selected = pyqtSignal(int)
    eraser_selected = pyqtSignal()
    undo_requested = pyqtSignal()
    redo_requested = pyqtSignal()
    clear_requested = pyqtSignal()
    snapshot_requested = pyqtSignal()
    click_through_toggled = pyqtSignal(bool)
    exit_requested = pyqtSignal()
    options_requested = pyqtSignal()

    def __init__(self, settings: AppSettings, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.settings = settings
        self._drag_pos: Optional[QPointF] = None
        self._click_through_active = False
        self._active_pen_index = -1
        self._eraser_active = False

        self._pen_buttons: List[PenButton] = []
        self._eraser_btn: Optional[ToolButton] = None
        self._ct_btn: Optional[ToolButton] = None

        self._setup_window()
        self._build_ui()
        self.move(settings.toolbar_x, settings.toolbar_y)

    @property
    def active_pen_index(self) -> int:
        """Get the currently active pen index."""
        return self._active_pen_index

    @active_pen_index.setter
    def active_pen_index(self, value: int) -> None:
        """Set the active pen index and update UI."""
        self.select_pen(value)

    def _setup_window(self) -> None:
        """Configure window flags for transparent, frameless, always-on-top behavior."""
        if self.parent():
            self.setWindowFlags(Qt.FramelessWindowHint | Qt.Dialog)
        else:
            self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)

    def _build_ui(self) -> None:
        """Build the toolbar UI components."""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(4)

        # Drag handle
        handle = QLabel("✦ gInk")
        handle.setAlignment(Qt.AlignCenter)
        handle.setStyleSheet(
            "color: rgba(200,200,200,200); font-size: 11px;"
            " font-weight: bold; letter-spacing: 1px;"
        )
        handle.setFixedHeight(20)
        layout.addWidget(handle)

        # Pen buttons row
        self._pen_row = QHBoxLayout()
        self._pen_row.setSpacing(4)
        for i, pen in enumerate(self.settings.pens):
            btn = PenButton(pen, i)
            btn.clicked.connect(lambda _, idx=i: self._on_pen_clicked(idx))
            self._pen_buttons.append(btn)
            self._pen_row.addWidget(btn)
        layout.addLayout(self._pen_row)

        # Separator
        sep = QLabel()
        sep.setFixedHeight(1)
        sep.setStyleSheet("background: rgba(255,255,255,40);")
        layout.addWidget(sep)

        # Tool buttons row 1
        tools1 = QHBoxLayout()
        tools1.setSpacing(4)

        self._eraser_btn = ToolButton("🧽", "橡皮擦  (划过删除路径)")
        self._eraser_btn.clicked.connect(self._on_eraser_clicked)
        tools1.addWidget(self._eraser_btn)

        self._undo_btn = ToolButton("↩", "撤销  (Ctrl+Z)")
        self._undo_btn.clicked.connect(self.undo_requested.emit)
        tools1.addWidget(self._undo_btn)

        self._redo_btn = ToolButton("↪", "重做  (Ctrl+Y)")
        self._redo_btn.clicked.connect(self.redo_requested.emit)
        tools1.addWidget(self._redo_btn)

        self._clear_btn = ToolButton("🗑", "清除全部  (Ctrl+Shift+Z)")
        self._clear_btn.clicked.connect(self.clear_requested.emit)
        tools1.addWidget(self._clear_btn)

        layout.addLayout(tools1)

        # Tool buttons row 2
        tools2 = QHBoxLayout()
        tools2.setSpacing(4)

        self._ct_btn = ToolButton("🖱", "鼠标模式  (点击后鼠标可操控底层窗口)")
        self._ct_btn.clicked.connect(self._on_click_through_clicked)
        tools2.addWidget(self._ct_btn)

        self._snap_btn = ToolButton("📷", "截图保存")
        self._snap_btn.clicked.connect(self._on_snapshot_clicked)
        tools2.addWidget(self._snap_btn)

        self._opts_btn = ToolButton("⚙", "设置")
        self._opts_btn.clicked.connect(self.options_requested.emit)
        tools2.addWidget(self._opts_btn)

        self._exit_btn = ToolButton("✕", "退出绘图  (ESC)")
        self._exit_btn.clicked.connect(self.exit_requested.emit)
        tools2.addWidget(self._exit_btn)

        layout.addLayout(tools2)
        self.setFixedWidth(210)

    def refresh_pens(self) -> None:
        """Rebuild pen buttons after settings change."""
        if not hasattr(self, '_pen_row') or not self._pen_row:
            return

        # Remove old pen buttons
        for btn in self._pen_buttons:
            self._pen_row.removeWidget(btn)
            btn.deleteLater()
        self._pen_buttons.clear()

        # Create new pen buttons
        for i, pen in enumerate(self.settings.pens):
            btn = PenButton(pen, i)
            btn.clicked.connect(lambda _, idx=i: self._on_pen_clicked(idx))
            self._pen_buttons.append(btn)
            self._pen_row.addWidget(btn)

        # Restore selection state
        if 0 <= self._active_pen_index < len(self._pen_buttons):
            self._pen_buttons[self._active_pen_index].set_selected(True)
        elif self._eraser_active and self._eraser_btn:
            self._eraser_btn.set_selected(True)

    def select_pen(self, index: int) -> None:
        """Select a pen by index."""
        self._active_pen_index = index
        self._eraser_active = False
        for i, btn in enumerate(self._pen_buttons):
            btn.set_selected(i == index)
        if self._eraser_btn:
            self._eraser_btn.set_selected(False)

    def select_eraser(self) -> None:
        """Select the eraser tool."""
        self._eraser_active = True
        self._active_pen_index = -1
        for btn in self._pen_buttons:
            btn.set_selected(False)
        if self._eraser_btn:
            self._eraser_btn.set_selected(True)

    def set_click_through_active(self, active: bool) -> None:
        """Set click-through mode active state."""
        self._click_through_active = active
        if self._ct_btn:
            self._ct_btn.set_selected(active)

    def _on_pen_clicked(self, index: int) -> None:
        """Handle pen button click."""
        self.select_pen(index)
        self._click_through_active = False
        if self._ct_btn:
            self._ct_btn.set_selected(False)
        self.pen_selected.emit(index)

    def _on_eraser_clicked(self) -> None:
        """Handle eraser button click."""
        self.select_eraser()
        self._click_through_active = False
        if self._ct_btn:
            self._ct_btn.set_selected(False)
        self.eraser_selected.emit()

    def _on_click_through_clicked(self) -> None:
        """Handle click-through toggle button click."""
        self._click_through_active = not self._click_through_active
        if self._ct_btn:
            self._ct_btn.set_selected(self._click_through_active)
        
        if self._click_through_active:
            self._active_pen_index = -1
            self._eraser_active = False
            for btn in self._pen_buttons:
                btn.set_selected(False)
            if self._eraser_btn:
                self._eraser_btn.set_selected(False)
        
        self.click_through_toggled.emit(self._click_through_active)

    def _on_snapshot_clicked(self) -> None:
        """Handle snapshot button click."""
        self.snapshot_requested.emit()

    def mousePressEvent(self, event) -> None:
        """Handle mouse press for dragging."""
        if event.button() == Qt.LeftButton:
            self._drag_pos = event.globalPos() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, event) -> None:
        """Handle mouse move for dragging."""
        if self._drag_pos and (event.buttons() & Qt.LeftButton):
            self.move(event.globalPos() - self._drag_pos)
            self.settings.toolbar_x = self.x()
            self.settings.toolbar_y = self.y()

    def mouseReleaseEvent(self, event) -> None:
        """Handle mouse release."""
        self._drag_pos = None

    def paintEvent(self, event) -> None:
        """Paint the toolbar background with glassmorphism effect."""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        rect = self.rect().adjusted(2, 2, -2, -2)

        # Glassmorphism background
        bg = QColor(20, 20, 28, 210)
        painter.setBrush(QBrush(bg))
        painter.setPen(QPen(QColor(255, 255, 255, 30), 1))
        painter.drawRoundedRect(rect, 12, 12)

        # Subtle top highlight
        from PyQt5.QtGui import QLinearGradient
        grad = QLinearGradient(rect.topLeft(), rect.center())
        grad.setColorAt(0, QColor(255, 255, 255, 25))
        grad.setColorAt(1, QColor(255, 255, 255, 0))
        painter.setBrush(QBrush(grad))
        painter.setPen(Qt.NoPen)
        painter.drawRoundedRect(rect, 12, 12)

        painter.end()
