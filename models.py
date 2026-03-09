"""
gInk PyQt5 - Models Module
Defines core data structures: PenConfig, Stroke, AppSettings
"""
from dataclasses import dataclass, field
from typing import List, Tuple, Optional
from PyQt5.QtGui import QColor
from PyQt5.QtCore import QPointF


@dataclass
class PenConfig:
    """
    Represents a configurable pen (color + width + opacity preset).
    Maps to gInk's pen concept: a named bundle of drawing attributes.
    """
    name: str = "Pen"
    color: QColor = field(default_factory=lambda: QColor(255, 0, 0))
    width: float = 4.0
    opacity: float = 1.0       # 0.0 ~ 1.0

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "color_r": self.color.red(),
            "color_g": self.color.green(),
            "color_b": self.color.blue(),
            "width": self.width,
            "opacity": self.opacity,
        }

    @staticmethod
    def from_dict(d: dict) -> "PenConfig":
        pc = PenConfig()
        pc.name = d.get("name", "Pen")
        pc.color = QColor(
            int(d.get("color_r", 255)),
            int(d.get("color_g", 0)),
            int(d.get("color_b", 0)),
        )
        pc.width = float(d.get("width", 4.0))
        pc.opacity = float(d.get("opacity", 1.0))
        return pc


@dataclass
class StrokePoint:
    """A single point in a stroke, with optional pressure."""
    x: float
    y: float
    pressure: float = 1.0       # 0.0 ~ 1.0, default full pressure

    def to_qpointf(self) -> QPointF:
        return QPointF(self.x, self.y)


@dataclass
class Stroke:
    """
    A single drawn stroke (a sequence of points with associated pen settings).
    Corresponds to one mouse-down → mouse-move* → mouse-up gesture.
    """
    pen: PenConfig
    points: List[StrokePoint] = field(default_factory=list)
    is_eraser: bool = False

    def add_point(self, x: float, y: float, pressure: float = 1.0):
        self.points.append(StrokePoint(x, y, pressure))

    def is_empty(self) -> bool:
        return len(self.points) < 2


@dataclass
class AppSettings:
    """
    Global application settings. Mirrors gInk's config.ini structure.
    """
    # Hotkeys
    hotkey_toggle: str = "ctrl+alt+g"
    hotkey_undo: str = "ctrl+z"
    hotkey_clear: str = "ctrl+shift+z"

    # UI
    toolbar_x: int = 100
    toolbar_y: int = 100
    always_on_top: bool = True

    # Pen presets (5 configurable pens like gInk)
    pens: List[PenConfig] = field(default_factory=lambda: [
        PenConfig("红色", QColor(220, 50, 50),   4.0, 1.0),
        PenConfig("蓝色", QColor(30, 120, 220),  4.0, 1.0),
        PenConfig("绿色", QColor(30, 180, 80),   4.0, 1.0),
        PenConfig("黄色", QColor(255, 200, 0),   6.0, 0.85),
        PenConfig("白色", QColor(240, 240, 240),  4.0, 1.0),
    ])

    # Eraser
    eraser_width: float = 20.0

    # Snapshot
    snapshot_folder: str = ""      # empty = desktop
    snapshot_key: str = ""

    # Language
    language: str = "zh-cn"

    def to_dict(self) -> dict:
        d = {
            "hotkey_toggle": self.hotkey_toggle,
            "hotkey_undo": self.hotkey_undo,
            "hotkey_clear": self.hotkey_clear,
            "toolbar_x": self.toolbar_x,
            "toolbar_y": self.toolbar_y,
            "always_on_top": self.always_on_top,
            "eraser_width": self.eraser_width,
            "snapshot_folder": self.snapshot_folder,
            "language": self.language,
        }
        for i, p in enumerate(self.pens):
            pd = p.to_dict()
            for k, v in pd.items():
                d[f"pen{i+1}_{k}"] = v
        return d

    @staticmethod
    def from_dict(d: dict) -> "AppSettings":
        s = AppSettings()
        s.hotkey_toggle = d.get("hotkey_toggle", s.hotkey_toggle)
        s.hotkey_undo = d.get("hotkey_undo", s.hotkey_undo)
        s.hotkey_clear = d.get("hotkey_clear", s.hotkey_clear)
        s.toolbar_x = int(d.get("toolbar_x", s.toolbar_x))
        s.toolbar_y = int(d.get("toolbar_y", s.toolbar_y))
        s.always_on_top = str(d.get("always_on_top", "True")).lower() == "true"
        s.eraser_width = float(d.get("eraser_width", s.eraser_width))
        s.snapshot_folder = d.get("snapshot_folder", s.snapshot_folder)
        s.language = d.get("language", s.language)

        pens = []
        for i in range(5):
            prefix = f"pen{i+1}_"
            keys = [k for k in d if k.startswith(prefix)]
            if keys:
                pen_dict = {k[len(prefix):]: d[k] for k in keys}
                pens.append(PenConfig.from_dict(pen_dict))
            else:
                pens.append(s.pens[i])
        s.pens = pens
        return s
