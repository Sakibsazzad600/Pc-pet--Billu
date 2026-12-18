"""Detects when a fullscreen game or app is in front, so Billu can sleep."""
import sys
import ctypes
from ctypes import wintypes

from PySide6.QtCore import QObject, QTimer, Signal

from . import config

IS_WINDOWS = sys.platform == "win32"

# SHQueryUserNotificationState results
QUNS_BUSY = 2                   # a fullscreen app is running
QUNS_RUNNING_D3D_FULL_SCREEN = 3
QUNS_PRESENTATION_MODE = 4

# Windows that cover the screen but are not "fullscreen apps"
IGNORED_CLASSES = {"Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd"}


class _MONITORINFO(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("rcMonitor", wintypes.RECT),
        ("rcWork", wintypes.RECT),
        ("dwFlags", wintypes.DWORD),
    ]


def _foreground_is_fullscreen(own_pid: int) -> bool:
    user32 = ctypes.windll.user32
    hwnd = user32.GetForegroundWindow()
    if not hwnd:
        return False

    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    if pid.value == own_pid:
        return False

    cls = ctypes.create_unicode_buffer(256)
    user32.GetClassNameW(hwnd, cls, 256)
    if cls.value in IGNORED_CLASSES:
        return False

    rect = wintypes.RECT()
    if not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
        return False
    monitor = user32.MonitorFromWindow(hwnd, 2)  # MONITOR_DEFAULTTONEAREST
    info = _MONITORINFO()
    info.cbSize = ctypes.sizeof(_MONITORINFO)
    if not user32.GetMonitorInfoW(monitor, ctypes.byref(info)):
        return False
    m = info.rcMonitor
    return (rect.left <= m.left and rect.top <= m.top
            and rect.right >= m.right and rect.bottom >= m.bottom)


def is_fullscreen_active(own_pid: int) -> bool:
    if not IS_WINDOWS:
        return False
    state = ctypes.c_int(0)
    try:
        if ctypes.windll.shell32.SHQueryUserNotificationState(ctypes.byref(state)) == 0:
            if state.value in (QUNS_BUSY, QUNS_RUNNING_D3D_FULL_SCREEN, QUNS_PRESENTATION_MODE):
                return True
    except Exception:
        pass
    try:
        # Borderless "windowed fullscreen" games are not caught above
        return _foreground_is_fullscreen(own_pid)
    except Exception:
        return False


class FullscreenWatcher(QObject):
    changed = Signal(bool)  # True = fullscreen app in front

    def __init__(self, own_pid: int, parent=None):
        super().__init__(parent)
        self._pid = own_pid
        self._active = False
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._check)
        self._timer.start(config.FULLSCREEN_CHECK_MS)

    def _check(self):
        now = is_fullscreen_active(self._pid)
        if now != self._active:
            self._active = now
            self.changed.emit(now)
