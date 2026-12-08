"""Gestura startup confirmation UI."""

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap, QIcon
from PySide6.QtWidgets import (
    QMainWindow,
    QWidget,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QHBoxLayout,
    QFrame,
    QComboBox
)

from app.mode import GesturaMode


class StartupUI(QMainWindow):

    start_requested = Signal(object)
    pause_requested = Signal()

    def __init__(self):
        super().__init__()

        self.assets_dir = Path(__file__).resolve().parent / "assets"

        self.setWindowTitle("Gestura")
        self.resize(1000, 700)

        central = QWidget()
        self.setCentralWidget(central)

        central.setStyleSheet("""
            QWidget {
                background-color: #FFFFFF;
            }
        """)

        main_layout = QVBoxLayout(central)

        main_layout.setContentsMargins(
            70,
            30,
            70,
            40
        )

        main_layout.setSpacing(0)

        logo_label = QLabel()

        logo_path = self.assets_dir / "gestura_logo.png"

        if logo_path.exists():
            self.setWindowIcon(QIcon(str(logo_path)))

        if logo_path.exists():
            pixmap = QPixmap(str(logo_path))
            pixmap = pixmap.scaled(
                150,
                150,
                Qt.KeepAspectRatio,
                Qt.SmoothTransformation
            )
            logo_label.setPixmap(pixmap)

        logo_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        main_layout.addWidget(logo_label)

        title = QLabel("GESTURA")

        title.setAlignment(Qt.AlignmentFlag.AlignCenter)

        title.setStyleSheet("""
            QLabel {
                color: #14213D;
                font-size: 48px;
                font-weight: 700;
                letter-spacing: 6px;
            }
        """)

        main_layout.addWidget(title)

        subtitle = QLabel(
            "Vision-Based Gesture and Gaze Interaction System"
        )

        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)

        subtitle.setStyleSheet("""
            QLabel {
                color: #667085;
                font-size: 20px;
            }
        """)

        main_layout.addWidget(subtitle)

        main_layout.addSpacing(35)

        features_layout = QHBoxLayout()

        features_layout.setSpacing(40)

        hand = self.create_feature(
            self.assets_dir / "hand_gesture.png",
            "Hand Gesture",
            "Control"
        )

        eye = self.create_eye_feature(
            self.assets_dir / "eye_gaze.png",
            "Eye Gaze",
            "Interaction"
        )

        mouse = self.create_feature(
            self.assets_dir / "mouse_control.png",
            "Intuitive",
            "Mouse Control"
        )

        features_layout.addWidget(hand)

        separator1 = QFrame()
        separator1.setFrameShape(QFrame.VLine)

        separator1.setStyleSheet("""
            QFrame {
                color: #E5E7EB;
            }
        """)

        features_layout.addWidget(separator1)

        features_layout.addWidget(eye)

        separator2 = QFrame()
        separator2.setFrameShape(QFrame.VLine)

        separator2.setStyleSheet("""
            QFrame {
                color: #E5E7EB;
            }
        """)

        features_layout.addWidget(separator2)

        features_layout.addWidget(mouse)

        main_layout.addLayout(features_layout)

        main_layout.addSpacing(35)

        line = QFrame()
        line.setFrameShape(QFrame.HLine)

        line.setStyleSheet("""
            QFrame {
                color: #E5E7EB;
            }
        """)

        main_layout.addWidget(line)

        main_layout.addSpacing(30)

        question = QLabel("Start Gestura?")

        question.setAlignment(Qt.AlignCenter)

        question.setStyleSheet("""
            QLabel {
                color: #101828;
                font-size: 32px;
                font-weight: 700;
            }
        """)

        main_layout.addWidget(question)

        description = QLabel(
            "Use your hand gestures and eye gaze to control your computer."
        )

        description.setAlignment(Qt.AlignmentFlag.AlignCenter)

        description.setStyleSheet("""
            QLabel {
                color: #667085;
                font-size: 18px;
            }
        """)

        main_layout.addWidget(description)

        main_layout.addSpacing(20)

        mode_label = QLabel("Select Gestura Mode")

        mode_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        mode_label.setStyleSheet("""
            QLabel {
                color: #101828;
                font-size: 18px;
                font-weight: 600;
            }
        """)

        main_layout.addWidget(mode_label)

        main_layout.addSpacing(10)

        self.mode_combo = QComboBox()

        self.mode_combo.addItem("Hand Gesture", GesturaMode.HAND_GESTURE)
        self.mode_combo.addItem("Eye Gaze (Coming Soon)", GesturaMode.EYE_GAZE)
        self.mode_combo.addItem("Virtual Mouse", GesturaMode.VIRTUAL_MOUSE)
        self.mode_combo.addItem("Smart Screen (Coming Soon)", GesturaMode.SMART_SCREEN)
        self.mode_combo.addItem("Gesture Command (Coming Soon)", GesturaMode.GESTURE_COMMAND)
        self.mode_combo.addItem("Combined (Coming Soon)", GesturaMode.COMBINED)

        self.supported_modes = {
            GesturaMode.HAND_GESTURE,
            GesturaMode.VIRTUAL_MOUSE,
        }

        for index in range(self.mode_combo.count()):
            if self.mode_combo.itemData(index) not in self.supported_modes:
                self.mode_combo.model().item(index).setEnabled(False)

        self.mode_combo.setFixedSize(400, 50)

        self.mode_combo.setStyleSheet("""
            QComboBox {
                background-color: white;
                color: #101828;
                border: 1px solid #D9E1EC;
                border-radius: 10px;
                padding: 8px 15px;
                font-size: 17px;
            }

            QComboBox:hover {
                border: 1px solid #1769FF;
            }

            QComboBox::drop-down {
                border: none;
                width: 35px;
            }

            QComboBox QAbstractItemView {
                background-color: white;
                color: #101828;
                selection-background-color: #1769FF;
                selection-color: white;
            }
        """)

        mode_layout = QHBoxLayout()
        mode_layout.addStretch()
        mode_layout.addWidget(self.mode_combo)
        mode_layout.addStretch()

        main_layout.addLayout(mode_layout)

        main_layout.addSpacing(25)

        buttons_layout = QHBoxLayout()

        buttons_layout.setSpacing(25)

        self.start_button = QPushButton("▶   Start Gestura")

        self.start_button.setFixedSize(350, 70)

        self.start_button.setCursor(Qt.PointingHandCursor)

        self.start_button.setStyleSheet("""
            QPushButton {
                background-color: #1769FF;
                color: white;
                border: none;
                border-radius: 15px;
                font-size: 20px;
                font-weight: 600;
            }

            QPushButton:hover {
                background-color: #0D5BE1;
            }

            QPushButton:pressed {
                background-color: #084BBE;
            }
        """)

        self.start_button.clicked.connect(self.start_gestura)

        self.pause_button = QPushButton("◷   Not Now")

        self.pause_button.setFixedSize(300, 70)

        self.pause_button.setCursor(Qt.PointingHandCursor)

        self.pause_button.setStyleSheet("""
            QPushButton {
                background-color: white;
                color: #101828;
                border: 1px solid #D9E1EC;
                border-radius: 15px;
                font-size: 20px;
                font-weight: 600;
            }

            QPushButton:hover {
                background-color: #F5F8FC;
            }

            QPushButton:pressed {
                background-color: #E9EEF5;
            }
        """)

        self.pause_button.clicked.connect(self.pause_gestura)

        buttons_layout.addStretch()
        buttons_layout.addWidget(self.start_button)
        buttons_layout.addWidget(self.pause_button)
        buttons_layout.addStretch()

        main_layout.addLayout(buttons_layout)

        main_layout.addStretch()

    def create_feature(self, image_path, line1, line2):
        widget = QWidget()

        layout = QVBoxLayout(widget)

        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        icon = QLabel()

        pixmap = QPixmap(str(image_path))

        if pixmap.isNull():
            print(f"ERROR: Could not load image: {image_path}")
        else:
            pixmap = pixmap.scaled(
                100,
                100,
                Qt.KeepAspectRatio,
                Qt.SmoothTransformation
            )

            icon.setPixmap(pixmap)

        icon.setAlignment(Qt.AlignmentFlag.AlignCenter)

        layout.addWidget(icon)

        text = QLabel(
            f"{line1}\n{line2}"
        )

        text.setAlignment(Qt.AlignmentFlag.AlignCenter)

        text.setStyleSheet("""
            QLabel {
                color: #475467;
                font-size: 18px;
            }
        """)

        layout.addWidget(text)

        return widget

    def create_eye_feature(self, image_path, line1, line2):
        widget = QWidget()

        layout = QVBoxLayout(widget)

        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        eye = QLabel()

        pixmap = QPixmap(str(image_path))

        if pixmap.isNull():
            print(f"ERROR: Could not load image: {image_path}")
        else:
            pixmap = pixmap.scaled(
                100,
                100,
                Qt.KeepAspectRatio,
                Qt.SmoothTransformation
            )

            eye.setPixmap(pixmap)

        eye.setAlignment(Qt.AlignmentFlag.AlignCenter)

        layout.addWidget(eye)

        text = QLabel(
            f"{line1}\n{line2}"
        )

        text.setAlignment(Qt.AlignmentFlag.AlignCenter)

        text.setStyleSheet("""
            QLabel {
                color: #475467;
                font-size: 18px;
            }
        """)

        layout.addWidget(text)

        return widget

    def start_gestura(self):
        selected_mode = self.mode_combo.currentData()

        if not isinstance(selected_mode, GesturaMode):
            return

        if selected_mode not in self.supported_modes:
            return

        self.start_requested.emit(selected_mode)

    def pause_gestura(self):
        self.pause_requested.emit()

    def show_startup(self):
        self.show()
        self.raise_()
        self.activateWindow()

    def closeEvent(self, event):
        event.ignore()
        self.hide()
        self.pause_requested.emit()
