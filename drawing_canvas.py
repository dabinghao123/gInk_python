"""
gInk PyQt5 - Drawing Canvas
The transparent, frameless, always-on-top overlay window.
Handles all mouse/tablet input and renders strokes via QPainter.

Architecture note (mirrors gInk):
  gInk used a WinForms Form with layered window and Microsoft Ink API.
  Here we use QWidget with WA_TranslucentBackground + Qt.FramelessWindowHint,
  rendering manually via QPainter with QPainterPath for smooth Bezier curves.
"""

import sys
from typing import List, Optional

from PyQt5.QtWidgets import QWidget, QApplication
from PyQt5.QtCore import (
    Qt, QPointF, QRectF, pyqtSignal, QTimer
)
from PyQt5.QtGui import (
    QPainter, QPen, QColor, QPainterPath,
    QCursor, QPixmap, QTabletEvent
)

from models import Stroke, StrokePoint, PenConfig, AppSettings

# Windows-specific: enable click-through via SetWindowLong
if sys.platform == "win32":
    import ctypes
    GWL_EXSTYLE = -20
    WS_EX_TRANSPARENT = 0x00000020
    WS_EX_LAYERED = 0x00080000


class DrawingCanvas(QWidget):
    """
    Full-screen transparent drawing surface.

    Modes
    -----
    drawing    : captures mouse events, paints strokes
    click_through : passes all input to underlying windows (Windows only)
    """

    # Emitted after each completed or ongoing stroke change
    strokes_changed = pyqtSignal()
    # Emitted when user presses ESC to exit drawing mode
    exit_requested = pyqtSignal()

    def __init__(self, settings: AppSettings, parent=None):
        super().__init__(parent)
        self.settings = settings

        # State
        self._strokes: List[Stroke] = []          # committed strokes
        self._redo_stack: List[Stroke] = []       # for redo
        self._current_stroke: Optional[Stroke] = None
        self._drawing = False
        self._click_through = False

        # Active tool
        self._active_pen: Optional[PenConfig] = None
        self._eraser_mode = False
        self._eraser_width = settings.eraser_width

        self._setup_window()
        self._setup_cursor()

    # ------------------------------------------------------------------ setup

    def _setup_window(self):
        flags = (
            Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.Tool               # no taskbar entry
            | Qt.NoDropShadowWindowHint
        )
        self.setWindowFlags(flags)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_StaticContents, True)
        self.setAttribute(Qt.WA_AcceptTouchEvents, True)
        self.setFocusPolicy(Qt.StrongFocus)

        # Only cover primary (main) screen
        app = QApplication.instance()
        if hasattr(app, 'screens') and app.screens():
            # Qt5.6+ / Qt6: use QScreen
            primary_screen = app.primaryScreen()
            geo = primary_screen.geometry()
        else:
            # Fallback for older Qt versions
            desktop = app.desktop()
            primary_screen_index = desktop.primaryScreen()
            geo = desktop.screenGeometry(primary_screen_index)
        self.setGeometry(geo)

    def _setup_cursor(self):
        self.setCursor(Qt.CrossCursor)

    # ------------------------------------------------------- public interface

    def set_pen(self, pen: PenConfig):
        """Switch to a drawing pen."""
        self._active_pen = pen
        self._eraser_mode = False
        self._click_through = False
        self._apply_click_through(False)
        self.setCursor(Qt.CrossCursor)

    def set_eraser(self):
        """Switch to eraser mode."""
        self._eraser_mode = True
        self._click_through = False
        self._apply_click_through(False)
        # Circular cursor showing eraser size
        pm = QPixmap(int(self._eraser_width * 2), int(self._eraser_width * 2))
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor(80, 80, 80), 2))
        p.setBrush(QColor(255, 255, 255, 100))
        p.drawEllipse(1, 1, int(self._eraser_width * 2) - 2,
                      int(self._eraser_width * 2) - 2)
        p.end()
        self.setCursor(QCursor(pm, int(self._eraser_width),
                               int(self._eraser_width)))

    def set_click_through(self, enabled: bool):
        """Toggle click-through mode (pass input to background windows)."""
        self._click_through = enabled
        self._apply_click_through(enabled)
        if enabled:
            self.setCursor(Qt.ArrowCursor)
        else:
            self.setCursor(Qt.CrossCursor)

    def undo(self):
        if self._strokes:
            self._redo_stack.append(self._strokes.pop())
            self.update()
            self.strokes_changed.emit()

    def redo(self):
        if self._redo_stack:
            self._strokes.append(self._redo_stack.pop())
            self.update()
            self.strokes_changed.emit()

    def clear_all(self):
        self._redo_stack.clear()
        self._strokes.clear()
        self._current_stroke = None
        self.update()
        self.strokes_changed.emit()

    def snapshot(self) -> QPixmap:
        """Capture current annotations as a QPixmap."""
        pm = QPixmap(self.size())
        pm.fill(Qt.transparent)
        painter = QPainter(pm)
        self._paint_strokes(painter)
        painter.end()
        return pm

    def has_strokes(self) -> bool:
        return bool(self._strokes)

    # -------------------------------------------------------- event handlers

    def mousePressEvent(self, event):
        if self._click_through:
            return
        if event.button() == Qt.LeftButton:
            self._begin_stroke(event.x(), event.y(), 1.0)

    def mouseMoveEvent(self, event):
        if self._click_through:
            return
        if self._drawing and (event.buttons() & Qt.LeftButton):
            self._extend_stroke(event.x(), event.y(), 1.0)

    def mouseReleaseEvent(self, event):
        if self._click_through:
            return
        if event.button() == Qt.LeftButton:
            self._end_stroke()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.exit_requested.emit()
        else:
            super().keyPressEvent(event)

    def tabletEvent(self, event: QTabletEvent):
        """Tablet/stylus support with pressure sensitivity."""
        if self._click_through:
            return
        pressure = event.pressure()

        # Detect eraser end of stylus
        if event.pointerType() == QTabletEvent.Eraser:
            if not self._eraser_mode:
                self.set_eraser()
        else:
            if self._eraser_mode and self._active_pen:
                self.set_pen(self._active_pen)

        if event.type() == QTabletEvent.TabletPress:
            self._begin_stroke(event.x(), event.y(), pressure)
        elif event.type() == QTabletEvent.TabletMove:
            if self._drawing:
                self._extend_stroke(event.x(), event.y(), pressure)
        elif event.type() == QTabletEvent.TabletRelease:
            self._end_stroke()
        event.accept()

    # -------------------------------------------------------- stroke lifecycle

    def _begin_stroke(self, x: float, y: float, pressure: float):
        self._drawing = True
        self._redo_stack.clear()

        if self._eraser_mode:
            # Eraser mode: drag to erase strokes
            self._eraser_last_pos = (x, y)
            self._erase_strokes_crossed(x, y)
            return
        else:
            if self._active_pen is None:
                self._active_pen = self.settings.pens[0]
            stroke = Stroke(pen=self._active_pen)

        stroke.add_point(x, y, pressure)
        self._current_stroke = stroke

    def _erase_strokes_crossed(self, x: float, y: float):
        """Delete stroke(s) that are near the given point (for eraser drag)."""
        hit_radius = self._eraser_width
        strokes_to_remove = []

        for stroke in self._strokes:
            if self._point_near_stroke(x, y, stroke, hit_radius):
                strokes_to_remove.append(stroke)

        if strokes_to_remove:
            for stroke in strokes_to_remove:
                self._strokes.remove(stroke)
                self._redo_stack.append(stroke)
            self.update()
            self.strokes_changed.emit()

    def _point_near_stroke(self, px: float, py: float, stroke: Stroke, radius: float) -> bool:
        """Check if point (px, py) is within radius of any segment in stroke."""
        points = stroke.points
        if not points:
            return False

        # Check distance to each segment
        for i in range(len(points) - 1):
            p1 = points[i]
            p2 = points[i + 1]
            dist = self._point_to_segment_distance(px, py, p1.x, p1.y, p2.x, p2.y)
            if dist <= radius:
                return True

        # Also check distance to the first/last point (for single-point strokes)
        if len(points) == 1:
            dist = ((px - points[0].x) ** 2 + (py - points[0].y) ** 2) ** 0.5
            return dist <= radius

        return False

    @staticmethod
    def _point_to_segment_distance(px: float, py: float, x1: float, y1: float, x2: float, y2: float) -> float:
        """Calculate the shortest distance from point P to line segment AB."""
        # Vector AB
        abx = x2 - x1
        aby = y2 - y1
        # Vector AP
        apx = px - x1
        apy = py - y1

        # Project AP onto AB
        ab_len_sq = abx * abx + aby * aby
        if ab_len_sq == 0:
            # A and B are the same point
            return (apx * apx + apy * apy) ** 0.5

        t = max(0, min(1, (apx * abx + apy * aby) / ab_len_sq))
        # Closest point on segment
        cx = x1 + t * abx
        cy = y1 + t * aby

        return ((px - cx) ** 2 + (py - cy) ** 2) ** 0.5

    def _extend_stroke(self, x: float, y: float, pressure: float):
        if self._eraser_mode:
            # Eraser drag mode: check all points along the drag path
            if hasattr(self, '_eraser_last_pos') and self._eraser_last_pos:
                last_x, last_y = self._eraser_last_pos
                # Interpolate points between last position and current position
                self._erase_along_line(last_x, last_y, x, y)
            self._eraser_last_pos = (x, y)
            return

        if self._current_stroke is None:
            return
        self._current_stroke.add_point(x, y, pressure)
        self.update()

    def _erase_along_line(self, x1: float, y1: float, x2: float, y2: float):
        """Erase strokes that are crossed by the line segment from (x1,y1) to (x2,y2)."""
        # Sample points along the line to ensure continuous erasing
        dist = ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5
        steps = max(1, int(dist / 5))  # Sample every ~5 pixels

        for i in range(steps + 1):
            t = i / steps if steps > 0 else 0
            x = x1 + t * (x2 - x1)
            y = y1 + t * (y2 - y1)
            self._erase_strokes_crossed(x, y)

    def _end_stroke(self):
        if self._eraser_mode:
            self._eraser_last_pos = None
            self._drawing = False
            return

        if self._current_stroke and not self._current_stroke.is_empty():
            self._strokes.append(self._current_stroke)
            self.strokes_changed.emit()
        self._current_stroke = None
        self._drawing = False
        self.update()

    # ---------------------------------------------------------------- painting

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setRenderHint(QPainter.SmoothPixmapTransform, True)

        # Fill with near-transparent so the widget exists visually
        painter.fillRect(self.rect(), QColor(0, 0, 0, 1))

        self._paint_strokes(painter)

        if self._current_stroke:
            self._paint_stroke(painter, self._current_stroke)

        painter.end()

    def _paint_strokes(self, painter: QPainter):
        for stroke in self._strokes:
            self._paint_stroke(painter, stroke)

    def _paint_stroke(self, painter: QPainter, stroke: Stroke):
        if len(stroke.points) < 2:
            # Single dot
            if stroke.points:
                pt = stroke.points[0]
                self._set_painter_pen(painter, stroke, pt.pressure)
                r = stroke.pen.width / 2
                painter.drawEllipse(QPointF(pt.x, pt.y), r, r)
            return

        # Variable-pressure drawing
        self._paint_variable_pressure(painter, stroke)

    def _paint_variable_pressure(self, painter: QPainter, stroke: Stroke):
        """Draw stroke with per-segment width based on stylus pressure."""
        pts = stroke.points
        color = QColor(stroke.pen.color)
        color.setAlphaF(stroke.pen.opacity)

        painter.setCompositionMode(QPainter.CompositionMode_SourceOver)

        if len(pts) == 2:
            avg_p = (pts[0].pressure + pts[1].pressure) / 2
            w = max(1.0, stroke.pen.width * avg_p)
            qpen = QPen(color, w, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
            painter.setPen(qpen)
            painter.drawLine(
                QPointF(pts[0].x, pts[0].y),
                QPointF(pts[1].x, pts[1].y)
            )
            return

        # Smooth bezier through control points
        path = self._build_smooth_path(pts)
        avg_pressure = sum(p.pressure for p in pts) / len(pts)
        w = max(1.0, stroke.pen.width * avg_pressure)
        qpen = QPen(color, w, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
        painter.setPen(qpen)
        painter.setBrush(Qt.NoBrush)
        painter.drawPath(path)

    def _build_smooth_path(self, points: list) -> QPainterPath:
        """Build a smooth Catmull-Rom-like path through the points."""
        path = QPainterPath()
        pts = [QPointF(p.x, p.y) for p in points]
        path.moveTo(pts[0])

        if len(pts) == 2:
            path.lineTo(pts[1])
            return path

        # Smooth bezier: use midpoints as anchors
        for i in range(1, len(pts) - 1):
            # Control point = midpoint between consecutive points
            mid_prev = QPointF(
                (pts[i - 1].x() + pts[i].x()) / 2,
                (pts[i - 1].y() + pts[i].y()) / 2,
            )
            mid_next = QPointF(
                (pts[i].x() + pts[i + 1].x()) / 2,
                (pts[i].y() + pts[i + 1].y()) / 2,
            )
            path.quadTo(pts[i], mid_next)

        path.lineTo(pts[-1])
        return path

    def _build_path(self, points: list) -> QPainterPath:
        path = QPainterPath()
        if not points:
            return path
        path.moveTo(points[0].x, points[0].y)
        for p in points[1:]:
            path.lineTo(p.x, p.y)
        return path

    def _set_painter_pen(self, painter: QPainter,
                         stroke: Stroke, pressure: float = 1.0):
        color = QColor(stroke.pen.color)
        color.setAlphaF(stroke.pen.opacity)
        w = max(1.0, stroke.pen.width * pressure)
        qpen = QPen(color, w, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
        painter.setPen(qpen)

    # ----------------------------------------------- platform click-through

    def _apply_click_through(self, enabled: bool):
        """On Windows, toggle WS_EX_TRANSPARENT for true click-through."""
        if sys.platform != "win32":
            # Fallback: just set mouse tracking off
            self.setAttribute(Qt.WA_TransparentForMouseEvents, enabled)
            return
        try:
            hwnd = int(self.winId())
            style = ctypes.windll.user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
            if enabled:
                style |= WS_EX_TRANSPARENT
            else:
                style &= ~WS_EX_TRANSPARENT
            ctypes.windll.user32.SetWindowLongW(hwnd, GWL_EXSTYLE, style)
        except Exception:
            self.setAttribute(Qt.WA_TransparentForMouseEvents, enabled)