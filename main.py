"""Gestura application entry point."""

from launcher import startup
from PySide6.QtWidgets import QApplication
import sys

def main() :
    
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    startup.startup_fn()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
    