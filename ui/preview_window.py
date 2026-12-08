"""PySide6 live camera preview."""

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import QWidget, QLabel, QVBoxLayout

from core.frame_buffer import LatestFrameBuffer


class PreviewWindow(QWidget):

    stop_requested = Signal()

    def __init__(self, frame_buffer: LatestFrameBuffer, refresh_interval: int = 33) -> None:
        super().__init__()

        if not isinstance(frame_buffer, LatestFrameBuffer):
            raise TypeError("Invalid frame buffer")

        if type(refresh_interval) is not int:
            raise TypeError("Refresh interval should be integer")

        if refresh_interval <= 0:
            raise ValueError("Refresh interval should be positive")

        self._frame_buffer = frame_buffer
        self._last_sequence = 0
        self._latest_image = None
        self._stop_emitted = False

        self.setWindowTitle("Gestura Preview")
        self.resize(800, 600)
        self.setMinimumSize(320, 240)

        self.preview_label = QLabel("Waiting for camera frames...")
        self.preview_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.preview_label.setStyleSheet("background-color: #151515; color: white;")

        layout = QVBoxLayout()
        layout.addWidget(self.preview_label)
        self.setLayout(layout)

        self._timer = QTimer(self)
        self._timer.setInterval(refresh_interval)
        self._timer.timeout.connect(self._refresh_frame)


    def start_preview(self) -> None:
        self._stop_emitted = False
        self._last_sequence = 0
        self._latest_image = None
        self.preview_label.clear()
        self.preview_label.setText("Waiting for camera frames...")
        self.show()
        self._timer.start()


    def stop_preview(self) -> None:
        self._timer.stop()
        self._latest_image = None
        self.preview_label.clear()
        self.preview_label.setText("Preview stopped")
        self.hide()


    def _refresh_frame(self) -> None:
        frame, sequence, timestamp = self._frame_buffer.get_if_new(self._last_sequence)

        if frame is None:
            return

        height, width, channels = frame.shape

        image = QImage(frame.data, width, height, frame.strides[0], QImage.Format.Format_BGR888)

        self._latest_image = image.copy()
        self._last_sequence = sequence

        self._render_image()


    def _render_image(self) -> None:
        if self._latest_image is None:
            return

        pixmap = QPixmap.fromImage(self._latest_image)

        pixmap = pixmap.scaled(self.preview_label.size(), Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)

        self.preview_label.setPixmap(pixmap)


    def _request_stop(self) -> None:
        if self._stop_emitted:
            return

        self._stop_emitted = True
        self._timer.stop()
        self.stop_requested.emit()


    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._render_image()


    def keyPressEvent(self, event) -> None:
        if event.key() in (Qt.Key.Key_Q, Qt.Key.Key_Escape):
            self._request_stop()
            event.accept()
            return

        super().keyPressEvent(event)


    def closeEvent(self, event) -> None:
        self._request_stop()
        event.accept()