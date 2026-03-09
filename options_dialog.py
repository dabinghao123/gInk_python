"""
gInk PyQt5 - Options Dialog
Settings window for configuring pens, hotkeys, and preferences.
"""

from PyQt5.QtWidgets import (
    QDialog, QTabWidget, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QLineEdit, QPushButton, QDoubleSpinBox, QSlider,
    QCheckBox, QColorDialog, QDialogButtonBox, QGroupBox,
    QFormLayout, QComboBox, QSpinBox
)
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QColor, QPalette, QFont

from models import AppSettings, PenConfig


class ColorButton(QPushButton):
    """A button that shows a color swatch and opens a color picker."""
    color_changed = pyqtSignal(QColor)

    def __init__(self, color: QColor, parent=None):
        super().__init__(parent)
        self._color = color
        self.setFixedSize(48, 24)
        self._update_style()
        self.clicked.connect(self._pick_color)

    def _update_style(self):
        c = self._color
        self.setStyleSheet(
            f"background-color: rgba({c.red()},{c.green()},"
            f"{c.blue()},{c.alpha()}); border: 1px solid #888;"
            f" border-radius: 4px;"
        )

    def _pick_color(self):
        new = QColorDialog.getColor(
            self._color, self, "选择颜色",
            QColorDialog.ShowAlphaChannel
        )
        if new.isValid():
            self._color = new
            self._update_style()
            self.color_changed.emit(new)

    @property
    def color(self) -> QColor:
        return self._color

    @color.setter
    def color(self, c: QColor):
        self._color = c
        self._update_style()


class PenSettingsWidget(QWidget):
    """Editor for a single PenConfig."""

    def __init__(self, pen: PenConfig, parent=None):
        super().__init__(parent)
        self._pen = pen
        self._build_ui()

    def _build_ui(self):
        layout = QFormLayout(self)
        layout.setLabelAlignment(Qt.AlignRight)

        # Name
        self._name_edit = QLineEdit(self._pen.name)
        layout.addRow("名称：", self._name_edit)

        # Color
        self._color_btn = ColorButton(self._pen.color)
        layout.addRow("颜色：", self._color_btn)

        # Width
        self._width_spin = QDoubleSpinBox()
        self._width_spin.setRange(1.0, 60.0)
        self._width_spin.setSingleStep(0.5)
        self._width_spin.setValue(self._pen.width)
        self._width_spin.setSuffix(" px")
        layout.addRow("笔宽：", self._width_spin)

        # Opacity
        self._opacity_slider = QSlider(Qt.Horizontal)
        self._opacity_slider.setRange(10, 100)
        self._opacity_slider.setValue(int(self._pen.opacity * 100))
        self._opacity_label = QLabel(f"{int(self._pen.opacity * 100)}%")
        self._opacity_slider.valueChanged.connect(
            lambda v: self._opacity_label.setText(f"{v}%")
        )
        opacity_row = QHBoxLayout()
        opacity_row.addWidget(self._opacity_slider)
        opacity_row.addWidget(self._opacity_label)
        layout.addRow("透明度：", opacity_row)

    def apply_to(self, pen: PenConfig):
        pen.name = self._name_edit.text().strip() or pen.name
        pen.color = self._color_btn.color
        pen.width = self._width_spin.value()
        pen.opacity = self._opacity_slider.value() / 100.0


class OptionsDialog(QDialog):
    """
    Multi-tab settings dialog.
    Tabs: 画笔 | 快捷键 | 通用
    """

    settings_applied = pyqtSignal(AppSettings)

    def __init__(self, settings: AppSettings, parent=None):
        super().__init__(parent)
        self._settings = settings
        self._pen_widgets: list[PenSettingsWidget] = []
        self.setWindowTitle("gInk 设置")
        self.setMinimumWidth(420)
        self._setup_window_flags()
        self._build_ui()
        self._apply_dark_theme()

    def _setup_window_flags(self):
        """Ensure dialog stays on top of the canvas."""
        self.setWindowFlags(
            self.windowFlags()
            | Qt.WindowStaysOnTopHint
        )

    def _apply_dark_theme(self):
        self.setStyleSheet("""
            QDialog, QWidget, QTabWidget::pane {
                background: #1e1e2e;
                color: #cdd6f4;
            }
            QTabBar::tab {
                background: #313244;
                color: #cdd6f4;
                padding: 6px 16px;
                border-radius: 4px 4px 0 0;
            }
            QTabBar::tab:selected {
                background: #45475a;
                color: #cba6f7;
            }
            QLineEdit, QDoubleSpinBox, QSpinBox, QComboBox {
                background: #313244;
                color: #cdd6f4;
                border: 1px solid #45475a;
                border-radius: 4px;
                padding: 3px 6px;
            }
            QPushButton {
                background: #45475a;
                color: #cdd6f4;
                border: none;
                border-radius: 4px;
                padding: 5px 12px;
            }
            QPushButton:hover { background: #585b70; }
            QPushButton:pressed { background: #313244; }
            QSlider::groove:horizontal {
                background: #45475a; height: 4px; border-radius: 2px;
            }
            QSlider::handle:horizontal {
                background: #cba6f7; width: 14px; height: 14px;
                margin: -5px 0; border-radius: 7px;
            }
            QGroupBox {
                border: 1px solid #45475a;
                border-radius: 6px;
                margin-top: 8px;
                color: #a6e3a1;
                font-weight: bold;
            }
            QGroupBox::title { subcontrol-origin: margin; left: 8px; }
            QDialogButtonBox QPushButton {
                min-width: 80px;
            }
        """)

    def _build_ui(self):
        layout = QVBoxLayout(self)
        tabs = QTabWidget()
        layout.addWidget(tabs)

        # ── Tab 1: Pens ──────────────────────────────
        pen_tab = QWidget()
        pen_layout = QVBoxLayout(pen_tab)
        pen_layout.setSpacing(8)

        pen_tabs = QTabWidget()
        for i, pen in enumerate(self._settings.pens):
            w = PenSettingsWidget(pen)
            self._pen_widgets.append(w)
            pen_tabs.addTab(w, f"画笔 {i + 1}")

        pen_layout.addWidget(pen_tabs)

        # Eraser width
        eraser_group = QGroupBox("橡皮擦")
        eg_layout = QFormLayout(eraser_group)
        self._eraser_spin = QDoubleSpinBox()
        self._eraser_spin.setRange(4.0, 100.0)
        self._eraser_spin.setValue(self._settings.eraser_width)
        self._eraser_spin.setSuffix(" px")
        eg_layout.addRow("橡皮擦宽度：", self._eraser_spin)
        pen_layout.addWidget(eraser_group)
        tabs.addTab(pen_tab, "🖊 画笔")

        # ── Tab 2: Hotkeys ───────────────────────────
        hk_tab = QWidget()
        hk_layout = QFormLayout(hk_tab)
        hk_layout.setLabelAlignment(Qt.AlignRight)

        self._hk_toggle = QLineEdit(self._settings.hotkey_toggle)
        self._hk_undo = QLineEdit(self._settings.hotkey_undo)
        self._hk_clear = QLineEdit(self._settings.hotkey_clear)

        hk_layout.addRow("开始/结束绘图：", self._hk_toggle)
        hk_layout.addRow("撤销：", self._hk_undo)
        hk_layout.addRow("清除全部：", self._hk_clear)

        note = QLabel("格式示例：ctrl+alt+g  |  f8  |  ctrl+z")
        note.setStyleSheet("color: #6c7086; font-size: 11px;")
        hk_layout.addRow("", note)
        tabs.addTab(hk_tab, "⌨ 快捷键")

        # ── Tab 3: General ───────────────────────────
        gen_tab = QWidget()
        gen_layout = QFormLayout(gen_tab)
        gen_layout.setLabelAlignment(Qt.AlignRight)

        self._aot_check = QCheckBox("始终置顶工具栏")
        self._aot_check.setChecked(self._settings.always_on_top)
        gen_layout.addRow("", self._aot_check)

        self._snap_folder = QLineEdit(self._settings.snapshot_folder)
        self._snap_folder.setPlaceholderText("留空 = 桌面")
        gen_layout.addRow("截图保存路径：", self._snap_folder)

        tabs.addTab(gen_tab, "⚙ 通用")

        # ── Buttons ──────────────────────────────────
        buttons = QDialogButtonBox(
            QDialogButtonBox.Ok | QDialogButtonBox.Cancel
        )
        buttons.accepted.connect(self._on_ok)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _on_ok(self):
        # Apply pen settings
        for w, pen in zip(self._pen_widgets, self._settings.pens):
            w.apply_to(pen)

        self._settings.eraser_width = self._eraser_spin.value()
        self._settings.hotkey_toggle = self._hk_toggle.text().strip()
        self._settings.hotkey_undo = self._hk_undo.text().strip()
        self._settings.hotkey_clear = self._hk_clear.text().strip()
        self._settings.always_on_top = self._aot_check.isChecked()
        self._settings.snapshot_folder = self._snap_folder.text().strip()

        self.settings_applied.emit(self._settings)
        self.accept()
