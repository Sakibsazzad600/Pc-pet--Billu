"""Speech bubble above the pet, and the small typing box."""
from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import QWidget, QLabel, QVBoxLayout, QLineEdit

from . import config

STYLE = ("QLabel{{background:#FFFDF8;color:{color};border:2px solid #D9843A;"
         "border-radius:14px;padding:10px 12px;font:10.5pt 'Segoe UI';}}")


class Bubble(QWidget):
    def __init__(self):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self._label = QLabel(self)
        self._label.setWordWrap(True)
        self._label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self._label.setStyleSheet(STYLE.format(color="#2B211B"))
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self._label)
        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self.hide)
        self._anchor = None

    def follow(self, pet: QWidget):
        self._anchor = pet

    def say(self, text: str, keep: bool = True, small: bool = False):
        """keep=True: stay until told otherwise; False: fade after BUBBLE_SECONDS."""
        if not text:
            return
        if len(text) > 600:
            text = text[:600].rsplit(" ", 1)[0] + " …"
        self._label.setStyleSheet(STYLE.format(color="#7A6A5E" if small else "#2B211B"))
        self._label.setText(text)
        self._label.setFixedWidth(260)
        self.adjustSize()
        self.reposition()
        self.show()
        self.raise_()
        if keep:
            self._hide_timer.stop()
        else:
            self._hide_timer.start(config.BUBBLE_SECONDS * 1000)

    def fade_later(self):
        if self.isVisible():
            self._hide_timer.start(config.BUBBLE_SECONDS * 1000)

    def reposition(self):
        if not self._anchor:
            return
        g = self._anchor.frameGeometry()
        screen = self._anchor.screen().availableGeometry()
        x = g.center().x() - self.width() // 2
        y = g.top() - self.height() + 6
        x = max(screen.left() + 4, min(x, screen.right() - self.width() - 4))
        if y < screen.top():
            y = g.bottom() + 4
        self.move(x, y)


class TypeBox(QWidget):
    submitted = Signal(str)

    def __init__(self):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.edit = QLineEdit(self)
        self.edit.setPlaceholderText("Billu ke kichu bolo…  (Enter = send, Esc = close)")
        self.edit.setFixedWidth(300)
        self.edit.setStyleSheet(
            "QLineEdit{background:#FFFDF8;color:#2B211B;border:2px solid #5AA9F2;"
            "border-radius:12px;padding:8px 10px;font:10.5pt 'Segoe UI';}")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.edit)
        self.edit.returnPressed.connect(self._send)

    def open_near(self, pet: QWidget):
        g = pet.frameGeometry()
        screen = pet.screen().availableGeometry()
        self.adjustSize()
        x = max(screen.left() + 4, min(g.center().x() - self.width() // 2, screen.right() - self.width() - 4))
        y = g.bottom() + 4
        if y + self.height() > screen.bottom():
            y = g.top() - self.height() - 4
        self.move(x, y)
        self.show()
        self.activateWindow()
        self.edit.setFocus()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.hide()
        else:
            super().keyPressEvent(e)

    def _send(self):
        text = self.edit.text().strip()
        self.edit.clear()
        if text:
            self.hide()
            self.submitted.emit(text)
