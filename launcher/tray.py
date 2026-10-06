"""System-tray integration."""

from pathlib import Path

from PySide6.QtWidgets import QSystemTrayIcon, QMenu
from PySide6.QtGui import QAction, QIcon, QPixmap, QCursor


class GesturaTray:

    def __init__(self, open_callback, quit_callback, mode):

        self.open_callback = open_callback
        self.quit_callback = quit_callback
        self.mode = mode

        self.assets_dir = Path(__file__).resolve().parent / "assets"

        self.tray = QSystemTrayIcon()

        logo_path = self.assets_dir / "gestura_logo.png"
        pixmap = QPixmap(str(logo_path))

        if not pixmap.isNull():
            self.tray.setIcon(QIcon(pixmap))
        else:
            print("Error: could not load:", logo_path)

        self.menu = QMenu()

        self.open_action = QAction("Open Gestura")
        self.open_action.triggered.connect(self.open_gestura)

        self.quit_action = QAction("Exit Gestura")
        self.quit_action.triggered.connect(self.quit_gestura)

        self.menu.addAction(self.open_action)
        self.menu.addSeparator()
        self.menu.addAction(self.quit_action)

        self.tray.setContextMenu(self.menu)
        print("Context menu attached:", self.tray.contextMenu())

        self.tray.show()
        print("Tray visible:", self.tray.isVisible())

        self.tray.activated.connect(self.tray_activated)

    def tray_activated(self, reason):
        print("TRAY ACTIVATED:", reason)

        if reason == QSystemTrayIcon.ActivationReason.Context:
            self.menu.popup(QCursor.pos())

    def open_gestura(self):
        if self.mode is None:
            print("Open Gestura clicked")
            self.menu.close()
            self.open_callback()
        else:
            print(f"Open Gestura clicked with mode: {self.mode.name}")
            self.menu.close()
            self.open_callback(self.mode)

    def quit_gestura(self):
        print("Exit Gestura clicked")
        self.menu.close()
        self.tray.hide()
        self.quit_callback()
        