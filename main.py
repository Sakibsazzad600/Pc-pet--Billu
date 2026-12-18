import sys

from PySide6.QtWidgets import QApplication

from billu.app import BilluApp


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Billu")
    app.setQuitOnLastWindowClosed(False)  # Billu lives in the tray
    _billu = BilluApp(app)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
