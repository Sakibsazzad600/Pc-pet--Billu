"""The pet itself: a small cat drawn with QPainter (no image files needed)."""
import math
import random

from PySide6.QtCore import Qt, QTimer, QPointF, QRectF, Signal, QPoint
from PySide6.QtGui import QPainter, QColor, QPen, QBrush, QPainterPath, QFont
from PySide6.QtWidgets import QWidget, QPushButton, QMenu

from . import config

FUR = QColor("#F2A65A")
FUR_DARK = QColor("#D9843A")
BELLY = QColor("#FFE3C2")
INK = QColor("#3B2A20")
PINK = QColor("#F28C9B")
ACCENT = QColor("#5AA9F2")


class PetWindow(QWidget):
    talk_requested = Signal()
    type_requested = Signal()
    close_conversation = Signal()
    hide_requested = Signal()
    quit_requested = Signal()
    moved = Signal()

    def __init__(self):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFixedSize(config.PET_SIZE, config.PET_SIZE)

        self.mode = "idle"  # idle | listening | thinking | talking | sleeping
        self._t = 0.0
        self._blink_until = 0.0
        self._next_blink = random.uniform(2, 5)
        self._drag_offset: QPoint | None = None

        self.close_btn = QPushButton("✕", self)
        self.close_btn.setFixedSize(26, 26)
        self.close_btn.move(config.PET_SIZE - 30, 4)
        self.close_btn.setCursor(Qt.PointingHandCursor)
        self.close_btn.setToolTip("Stop listening")
        self.close_btn.setStyleSheet(
            "QPushButton{background:#E5484D;color:white;border:none;border-radius:13px;"
            "font-weight:bold;font-size:13px}QPushButton:hover{background:#C8343A}")
        self.close_btn.clicked.connect(self.close_conversation.emit)
        self.close_btn.hide()

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(1000 // config.FPS)

        self._place_default()

    # --- public -----------------------------------------------------------
    def set_mode(self, mode: str):
        self.mode = mode
        self.update()

    def set_conversation(self, active: bool):
        self.close_btn.setVisible(active)

    def pause(self):
        self._timer.stop()

    def resume(self):
        if not self._timer.isActive():
            self._timer.start(1000 // config.FPS)

    # --- internals --------------------------------------------------------
    def _place_default(self):
        screen = self.screen().availableGeometry()
        self.move(screen.right() - config.PET_SIZE - 40, screen.bottom() - config.PET_SIZE)

    def _tick(self):
        self._t += 1 / config.FPS
        if self.mode != "sleeping" and self._t >= self._next_blink:
            self._blink_until = self._t + 0.15
            self._next_blink = self._t + random.uniform(2.5, 6)
        self.update()

    # --- mouse ------------------------------------------------------------
    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._drag_offset = e.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, e):
        if self._drag_offset is not None and e.buttons() & Qt.LeftButton:
            self.move(e.globalPosition().toPoint() - self._drag_offset)
            self.moved.emit()

    def mouseReleaseEvent(self, e):
        self._drag_offset = None

    def mouseDoubleClickEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.talk_requested.emit()

    def contextMenuEvent(self, e):
        menu = QMenu(self)
        menu.addAction("Talk to Billu", self.talk_requested.emit)
        menu.addAction("Type to Billu", self.type_requested.emit)
        menu.addSeparator()
        menu.addAction("Hide", self.hide_requested.emit)
        menu.addAction("Quit", self.quit_requested.emit)
        menu.exec(e.globalPos())

    # --- drawing ----------------------------------------------------------
    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        s = config.PET_SIZE
        t = self._t

        breathe = math.sin(t * (1.2 if self.mode == "sleeping" else 2.2)) * (2.5 if self.mode == "sleeping" else 1.5)
        bounce = abs(math.sin(t * 6)) * 3 if self.mode == "talking" else 0
        cx, base = s / 2, s - 8 - bounce

        # shadow
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 40))
        p.drawEllipse(QRectF(cx - 42, s - 14, 84, 10))

        # listening ring
        if self.mode == "listening":
            r = 52 + (t * 30 % 14)
            alpha = int(150 * (1 - (t * 30 % 14) / 14))
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor(ACCENT.red(), ACCENT.green(), ACCENT.blue(), alpha), 3))
            p.drawEllipse(QPointF(cx, base - 42), r, r)

        # tail
        sway = math.sin(t * 2) * 8
        tail = QPainterPath(QPointF(cx + 30, base - 14))
        tail.cubicTo(cx + 60, base - 20, cx + 55 + sway, base - 60, cx + 44 + sway, base - 70)
        p.setPen(QPen(FUR_DARK, 9, Qt.SolidLine, Qt.RoundCap))
        p.setBrush(Qt.NoBrush)
        p.drawPath(tail)

        # body
        p.setPen(QPen(FUR_DARK, 2))
        p.setBrush(FUR)
        body_h = 46 + breathe
        p.drawEllipse(QRectF(cx - 36, base - body_h, 72, body_h))
        p.setPen(Qt.NoPen)
        p.setBrush(BELLY)
        p.drawEllipse(QRectF(cx - 20, base - body_h + 12, 40, body_h - 14))

        # head
        hy = base - body_h - 30 + (6 if self.mode == "sleeping" else 0)
        ear_lift = -4 if self.mode == "listening" else 0
        p.setPen(QPen(FUR_DARK, 2))
        p.setBrush(FUR)
        for side in (-1, 1):
            ear = QPainterPath()
            ear.moveTo(cx + side * 30, hy - 6)
            ear.lineTo(cx + side * 26, hy - 36 + ear_lift)
            ear.lineTo(cx + side * 8, hy - 20)
            ear.closeSubpath()
            p.drawPath(ear)
        p.drawEllipse(QRectF(cx - 36, hy - 28, 72, 58))
        p.setPen(Qt.NoPen)
        p.setBrush(PINK)
        for side in (-1, 1):
            inner = QPainterPath()
            inner.moveTo(cx + side * 26, hy - 12)
            inner.lineTo(cx + side * 24, hy - 28 + ear_lift)
            inner.lineTo(cx + side * 14, hy - 18)
            inner.closeSubpath()
            p.drawPath(inner)

        # eyes
        closed = self.mode == "sleeping" or t < self._blink_until
        p.setPen(QPen(INK, 2.5, Qt.SolidLine, Qt.RoundCap))
        for side in (-1, 1):
            ex = cx + side * 14
            if closed:
                p.drawArc(QRectF(ex - 6, hy - 4, 12, 8), 200 * 16, 140 * 16)
            elif self.mode == "thinking":
                p.setBrush(INK)
                p.drawEllipse(QRectF(ex - 4 + 2, hy - 8, 8, 9))
                p.setBrush(Qt.NoBrush)
            else:
                p.setBrush(INK)
                p.drawEllipse(QRectF(ex - 5, hy - 7, 10, 12))
                p.setPen(Qt.NoPen)
                p.setBrush(QColor("white"))
                p.drawEllipse(QRectF(ex - 2, hy - 5, 4, 4))
                p.setPen(QPen(INK, 2.5, Qt.SolidLine, Qt.RoundCap))
                p.setBrush(Qt.NoBrush)

        # nose + mouth
        p.setPen(Qt.NoPen)
        p.setBrush(PINK)
        p.drawEllipse(QRectF(cx - 3, hy + 6, 6, 4))
        p.setPen(QPen(INK, 2, Qt.SolidLine, Qt.RoundCap))
        if self.mode == "talking":
            open_ = 3 + abs(math.sin(t * 14)) * 6
            p.setBrush(QColor("#8C3B3B"))
            p.drawEllipse(QRectF(cx - 5, hy + 11, 10, open_))
        else:
            p.setBrush(Qt.NoBrush)
            p.drawArc(QRectF(cx - 8, hy + 7, 8, 7), 180 * 16, 180 * 16)
            p.drawArc(QRectF(cx, hy + 7, 8, 7), 180 * 16, 180 * 16)

        # whiskers
        p.setPen(QPen(INK, 1.2))
        for side in (-1, 1):
            for dy in (-2, 4):
                p.drawLine(QPointF(cx + side * 20, hy + 8 + dy), QPointF(cx + side * 40, hy + 6 + dy * 1.6))

        # extras
        if self.mode == "sleeping":
            p.setPen(QColor(INK))
            for i in range(3):
                phase = (t * 0.6 + i / 3) % 1
                f = QFont("Segoe UI", 8 + i * 3, QFont.Bold)
                p.setFont(f)
                c = QColor(INK)
                c.setAlpha(int(255 * (1 - phase)))
                p.setPen(c)
                p.drawText(QPointF(cx + 30 + i * 8, hy - 6 - phase * 18 - i * 5), "z")
        elif self.mode == "thinking":
            p.setPen(Qt.NoPen)
            for i in range(3):
                a = 0.3 + 0.7 * (math.sin(t * 6 - i) * 0.5 + 0.5)
                c = QColor(INK)
                c.setAlphaF(a)
                p.setBrush(c)
                p.drawEllipse(QPointF(cx + 26 + i * 9, hy - 22), 3.5, 3.5)
        p.end()
