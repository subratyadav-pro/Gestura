"""System tray integration for Gestura."""

from pathlib import Path

from PySide6.QtWidgets import QSystemTrayIcon, QMenu
from PySide6.QtGui import QAction, QIcon

from app.runtime_state import RuntimeState


class GesturaTray:

    def __init__(
        self,
        open_callback,
        pause_callback,
        resume_callback,
        retry_callback,
        quit_callback
    ):

        self.assets_dir = Path(__file__).resolve().parent / "assets"

        logo_path = self.assets_dir / "gestura_logo.png"

        self.tray = QSystemTrayIcon(QIcon(str(logo_path)))
        self.tray.setToolTip("Gestura")

        self.menu = QMenu()

        self.status_action = QAction("Status: Ready", self.menu)
        self.status_action.setEnabled(False)

        self.open_action = QAction("Open Gestura", self.menu)
        self.pause_action = QAction("Pause Gestura", self.menu)
        self.resume_action = QAction("Resume Gestura", self.menu)
        self.retry_action = QAction("Retry Cleanup", self.menu)
        self.quit_action = QAction("Exit Gestura", self.menu)

        self.open_action.triggered.connect(open_callback)
        self.pause_action.triggered.connect(pause_callback)
        self.resume_action.triggered.connect(resume_callback)
        self.retry_action.triggered.connect(retry_callback)
        self.quit_action.triggered.connect(quit_callback)

        self.menu.addAction(self.status_action)
        self.menu.addSeparator()

        self.menu.addAction(self.open_action)
        self.menu.addAction(self.pause_action)
        self.menu.addAction(self.resume_action)
        self.menu.addAction(self.retry_action)

        self.menu.addSeparator()
        self.menu.addAction(self.quit_action)

        self.tray.setContextMenu(self.menu)

        self.tray.activated.connect(
            self._on_tray_activated
        )

        self.open_callback = open_callback

        self.update_state(RuntimeState.IDLE)
        self.tray.show()


    def _on_tray_activated(self, reason):

        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:

            if self.open_action.isEnabled():
                self.open_callback()


    def update_state(
        self,
        state: RuntimeState,
        can_resume: bool = False,
        exiting: bool = False
    ):

        self.status_action.setText(
            f"Status: {state.name.replace('_', ' ').title()}"
        )

        self.tray.setToolTip(
            f"Gestura - {state.name}"
        )

        self.open_action.setEnabled(
            state is RuntimeState.IDLE and not exiting
        )

        self.pause_action.setEnabled(
            state in (
                RuntimeState.STARTING,
                RuntimeState.RUNNING
            ) and not exiting
        )

        self.resume_action.setEnabled(
            state is RuntimeState.IDLE
            and can_resume
            and not exiting
        )

        self.retry_action.setVisible(
            state is RuntimeState.CLEANUP_FAILED
        )

        self.retry_action.setEnabled(
            state is RuntimeState.CLEANUP_FAILED
        )

        self.quit_action.setEnabled(
            not exiting and state is not RuntimeState.FAILED
        )


    def show(self):
        self.tray.show()


    def hide(self):
        self.tray.hide()


    def notify(self, title: str, message: str):

        self.tray.showMessage(
            title,
            message,
            QSystemTrayIcon.MessageIcon.Information,
            3000
        )