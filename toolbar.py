"""
gInk PyQt5 - Toolbar
The floating, draggable toolbar that hosts pen/tool buttons.
Mirrors gInk's compact toolbar design philosophy.
"""

from PyQt5.QtWidgets import (
    QWidget, QHBoxLayout, QVBoxLayout, QPushButton,
    QLabel, QSizePolicy, QApplication
)
from PyQt5.QtCore import (
    Qt, QPoint, QPointF, QSize, pyqtSignal, QPropertyAnimation,
    QEasingCurve, QRect
)
from PyQt5.QtGui import (
    QColor, QPainter, QBrush, QPen, QFont,
    QIcon, QPixmap, QPainterPath, QLinearGradient
)

from models import PenConfig, AppSettings


# ─────────────────────────── Pen Button ─────────────────────────────────────

class PenButton(QPushButton):
    """A circular button representing one configured pen."""

    def __init__(self, pen: PenConfig, index: int, parent=None):
        super().__init__(parent)
        self.pen = pen
        self.index = index
        self._selected = False
        self.setFixedSize(36, 36)
        self.setToolTip(f"{pen.name}  (宽度: {pen.width:.0f}px)")
        self.setCursor(Qt.PointingHandCursor)
        self.setCheckable(True)

    def set_selected(self, selected: bool):
        self._selected = selected
        self.setChecked(selected)
        self.update()

    def paintEvent(self, event):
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
        dot_color = QColor(255, 255, 255, 200) if self._is_dark(color) \
            else QColor(0, 0, 0, 160)
        painter.setBrush(QBrush(dot_color))
        painter.drawEllipse(center, dot_r, dot_r)

        painter.end()

    @staticmethod
    def _is_dark(color: QColor) -> bool:
        luminance = 0.299 * color.red() + 0.587 * color.green() \
                    + 0.114 * color.blue()
        return luminance < 128


# ─────────────────────────── Tool Button ────────────────────────────────────

class ToolButton(QPushButton):
    """Generic icon tool button (eraser, undo, clear, snapshot, exit…)."""

    def __init__(self, icon_text: str, tooltip: str, parent=None):
        super().__init__(parent)
        self.icon_text = icon_text
        self.setFixedSize(32, 32)
        self.setToolTip(tooltip)
        self.setCursor(Qt.PointingHandCursor)
        self.setCheckable(False)
        self._selected = False

    def set_selected(self, v: bool):
        self._selected = v
        self.update()

    def paintEvent(self, event):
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


# ─────────────────────────── Toolbar ────────────────────────────────────────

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

    def __init__(self, settings: AppSettings, parent=None):
        super().__init__(parent)
        self.settings = settings
        self._drag_pos = None
        self._click_through_active = False
        self._active_pen_index = -1
        self._eraser_active = False

        self._pen_buttons: list[PenButton] = []
        self._eraser_btn: ToolButton = None
        self._ct_btn: ToolButton = None

        self._setup_window()
        self._build_ui()
        self.move(settings.toolbar_x, settings.toolbar_y)

    # ----------------------------------------------------------------- window

    def _setup_window(self):
        # If parent is provided (DrawingCanvas), use Dialog flag to stay above parent
        # otherwise fall back to standalone Tool window
        if self.parent():
            self.setWindowFlags(
                Qt.FramelessWindowHint
                | Qt.Dialog
            )
        else:
            self.setWindowFlags(
                Qt.FramelessWindowHint
                | Qt.WindowStaysOnTopHint
                | Qt.Tool
            )
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)

    # ----------------------------------------------------------------- UI

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(4)

        # ── Drag handle ──────────────────────────────
        handle = QLabel("✦ gInk")
        handle.setAlignment(Qt.AlignCenter)
        handle.setStyleSheet(
            "color: rgba(200,200,200,200); font-size: 11px;"
            " font-weight: bold; letter-spacing: 1px;"
        )
        handle.setFixedHeight(20)
        layout.addWidget(handle)

        # ── Pen buttons ──────────────────────────────
        self._pen_row = QHBoxLayout()
        self._pen_row.setSpacing(4)
        for i, pen in enumerate(self.settings.pens):
            btn = PenButton(pen, i)
            btn.clicked.connect(lambda _, idx=i: self._on_pen_clicked(idx))
            self._pen_buttons.append(btn)
            self._pen_row.addWidget(btn)
        layout.addLayout(self._pen_row)

        # ── Separator ────────────────────────────────
        sep = QLabel()
        sep.setFixedHeight(1)
        sep.setStyleSheet("background: rgba(255,255,255,40);")
        layout.addWidget(sep)

        # ── Tool buttons row 1 ───────────────────────
        tools1 = QHBoxLayout()
        tools1.setSpacing(4)

        self._eraser_btn = ToolButton("⬜", "橡皮擦  (划过删除路径)")
        self._eraser_btn.clicked.connect(self._on_eraser_clicked)
        tools1.addWidget(self._eraser_btn)

        self._undo_btn = ToolButton("↩", "撤销  (Ctrl+Z)")
        self._undo_btn.clicked.connect(self.undo_requested)
        tools1.addWidget(self._undo_btn)

        self._redo_btn = ToolButton("↪", "重做  (Ctrl+Y)")
        self._redo_btn.clicked.connect(self.redo_requested)
        tools1.addWidget(self._redo_btn)

        self._clear_btn = ToolButton("🗑", "清除全部  (Ctrl+Shift+Z)")
        self._clear_btn.clicked.connect(self.clear_requested)
        tools1.addWidget(self._clear_btn)

        layout.addLayout(tools1)

        # ── Tool buttons row 2 ───────────────────────
        tools2 = QHBoxLayout()
        tools2.setSpacing(4)

        self._ct_btn = ToolButton("🖱", "穿透模式  (点击后鼠标可操控底层窗口)")
        self._ct_btn.clicked.connect(self._on_click_through_clicked)
        tools2.addWidget(self._ct_btn)

        self._snap_btn = ToolButton("📷", "截图保存")
        self._snap_btn.clicked.connect(self._on_snapshot_clicked)
        tools2.addWidget(self._snap_btn)

        self._opts_btn = ToolButton("⚙", "设置")
        self._opts_btn.clicked.connect(self.options_requested)
        tools2.addWidget(self._opts_btn)

        self._exit_btn = ToolButton("✕", "退出绘图  (ESC)")
        self._exit_btn.clicked.connect(self.exit_requested)
        tools2.addWidget(self._exit_btn)

        layout.addLayout(tools2)

        self.setFixedWidth(210)

    # ----------------------------------------------------------------- public

    def refresh_pens(self):
        """Rebuild pen buttons after settings change."""
        if not hasattr(self, '_pen_row') or not self._pen_row:
            return

        # 删除旧的画笔按钮
        for btn in self._pen_buttons:
            self._pen_row.removeWidget(btn)
            btn.deleteLater()
        self._pen_buttons.clear()

        # 创建新的画笔按钮
        for i, pen in enumerate(self.settings.pens):
            btn = PenButton(pen, i)
            btn.clicked.connect(lambda _, idx=i: self._on_pen_clicked(idx))
            self._pen_buttons.append(btn)
            self._pen_row.addWidget(btn)

        # 恢复选中状态
        if self._active_pen_index >= 0 and self._active_pen_index < len(self._pen_buttons):
            self._pen_buttons[self._active_pen_index].set_selected(True)
        elif self._eraser_active:
            self._eraser_btn.set_selected(True)

    def select_pen(self, index: int):
        self._active_pen_index = index
        self._eraser_active = False
        for i, btn in enumerate(self._pen_buttons):
            btn.set_selected(i == index)
        if self._eraser_btn:
            self._eraser_btn.set_selected(False)

    def select_eraser(self):
        self._eraser_active = True
        self._active_pen_index = -1
        for btn in self._pen_buttons:
            btn.set_selected(False)
        if self._eraser_btn:
            self._eraser_btn.set_selected(True)

    def set_click_through_active(self, active: bool):
        self._click_through_active = active
        if self._ct_btn:
            self._ct_btn.set_selected(active)

    # ---------------------------------------------------------------- events

    def _on_pen_clicked(self, index: int):
        self.select_pen(index)
        # 取消鼠标穿透按钮的选中状态和内部状态
        self._click_through_active = False
        if self._ct_btn:
            self._ct_btn.set_selected(False)
        self.pen_selected.emit(index)

    def _on_eraser_clicked(self):
        self.select_eraser()
        # 取消鼠标穿透按钮的选中状态和内部状态
        self._click_through_active = False
        if self._ct_btn:
            self._ct_btn.set_selected(False)
        self.eraser_selected.emit()

    def _on_click_through_clicked(self):
        self._click_through_active = not self._click_through_active
        self._ct_btn.set_selected(self._click_through_active)
        # 如果启用了穿透模式，取消所有画笔和橡皮擦的选中状态
        if self._click_through_active:
            self._active_pen_index = -1
            self._eraser_active = False
            for btn in self._pen_buttons:
                btn.set_selected(False)
            if self._eraser_btn:
                self._eraser_btn.set_selected(False)
        self.click_through_toggled.emit(self._click_through_active)

    def _on_snapshot_clicked(self):
        print("[gInk] 截图按钮被点击")
        self.snapshot_requested.emit()

    # ─── drag ─────────────────────────────────────────────────────────────

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._drag_pos = event.globalPos() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, event):
        if self._drag_pos and (event.buttons() & Qt.LeftButton):
            self.move(event.globalPos() - self._drag_pos)
            self.settings.toolbar_x = self.x()
            self.settings.toolbar_y = self.y()

    def mouseReleaseEvent(self, event):
        self._drag_pos = None

    # ─── painting ─────────────────────────────────────────────────────────

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        rect = self.rect().adjusted(2, 2, -2, -2)

        # Glassmorphism background
        bg = QColor(20, 20, 28, 210)
        painter.setBrush(QBrush(bg))
        painter.setPen(QPen(QColor(255, 255, 255, 30), 1))
        painter.drawRoundedRect(rect, 12, 12)

        # Subtle top highlight
        grad = QLinearGradient(rect.topLeft(), rect.center())
        grad.setColorAt(0, QColor(255, 255, 255, 25))
        grad.setColorAt(1, QColor(255, 255, 255, 0))
        painter.setBrush(QBrush(grad))
        painter.setPen(Qt.NoPen)
        painter.drawRoundedRect(rect, 12, 12)

        painter.end()
