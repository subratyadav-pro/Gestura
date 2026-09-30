"""System-tray integration."""
from PySide6.QtWidgets import (
    QSystemTrayIcon,
    QMenu
)
from PySide6.QtGui import QAction, QIcon, QPixmap, QCursor
from pathlib import Path

class GesturaTray:

    def __init__(self, open_callback, quit_callback):

        self.open_callback = open_callback
        self.quit_callback = quit_callback
        
        self.assets_dir = Path(__file__).resolve().parent / "assets"
        
        
        # Create tray icon
        self.tray = QSystemTrayIcon()

        # You can later replace this with Gestura logo
        logo_path = self.assets_dir/ "gestura_logo.png"
        pixmap = QPixmap(str(logo_path))
        if not pixmap.isNull():
            
            self.tray.setIcon(QIcon(pixmap))
        else:
            print("Error : could not load: ", logo_path)

        

        # Create menu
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

        # Show tray icon
        self.tray.show()
        print("Tray visible: ", self.tray.isVisible())
        
        self.tray.activated.connect(self.tray_activated)

    def tray_activated(self, reason):
        print("TRAY ACTIVATED:", reason)
        if reason == QSystemTrayIcon.ActivationReason.Context:
            self.menu.popup(QCursor.pos())

    def open_gestura(self):
        print("Open gestura clicked ")
        self.open_callback()

    def quit_gestura(self):
        print("Exit Gestura clicked")
        self.tray.hide()
        self.quit_callback()