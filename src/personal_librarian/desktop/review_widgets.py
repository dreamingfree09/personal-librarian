"""Presentation-only review panes; loading and authority stay in ReviewPage."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QSizePolicy, QVBoxLayout, QWidget

from personal_librarian.desktop.quiet_archive import text_label
from personal_librarian.desktop.ui_helpers import (
    display_timestamp, format_bytes, item_filename, metadata_blocks,
)


def review_metadata(item: dict, *, similar: bool) -> tuple[str, str]:
    """Similar evidence never inherits Exact owner-choice presentation fields."""
    primary, technical = metadata_blocks(item)
    if similar:
        primary = (
            f"{item_filename(item)}\nSource: {item.get('source') or '—'}\n"
            f"Size: {format_bytes(item.get('size_bytes'))}\n"
            f"Modified: {display_timestamp(item.get('observed_modified_at'))}\n"
            f"Instance {item.get('physical_instance_id')} · Content {item.get('content_identity_id')}"
        )
    return primary, technical


class MemberPreview(QWidget):
    """A bounded image with explicit loading/unavailable states and plain metadata."""
    enlarge_requested = Signal()

    def __init__(self, name: str, *, horizontal: bool = False) -> None:
        super().__init__()
        self.setAccessibleName(name)
        self.image = QImage()
        self.image_label = QLabel("Select a file to inspect its preview.")
        self.image_label.setTextFormat(Qt.PlainText)
        self.image_label.setWordWrap(True)
        self.image_label.setAlignment(Qt.AlignCenter)
        self.image_label.setMinimumSize(0, 230)
        self.image_label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.image_label.setStyleSheet("background: #E9EEEA; color: #405B55; border-radius: 10px; padding: 6px;")
        self.image_label.setAccessibleName(f"{name} image and loading status")
        self.metadata = text_label("No file selected")
        self.metadata.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.metadata.setAccessibleName(f"{name} file information")
        self.technical = text_label("")
        self.technical.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.technical.hide()
        self.details_button = QPushButton("Show file details")
        self.details_button.setCheckable(True)
        self.details_button.toggled.connect(self._show_details)
        self.enlarge_button = QPushButton("Enlarge preview")
        self.enlarge_button.setEnabled(False)
        self.enlarge_button.clicked.connect(self.enlarge_requested)
        info = QWidget()
        form = QVBoxLayout(info)
        form.setContentsMargins(0, 0, 0, 0)
        form.addWidget(self.metadata)
        form.addWidget(self.enlarge_button)
        form.addWidget(self.details_button)
        form.addWidget(self.technical)
        form.addStretch()
        layout = QHBoxLayout(self) if horizontal else QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(16)
        layout.addWidget(self.image_label, 3 if horizontal else 0)
        layout.addWidget(info, 2 if horizontal else 0)

    def _show_details(self, shown: bool) -> None:
        self.technical.setVisible(shown)
        self.details_button.setText("Hide file details" if shown else "Show file details")

    def clear(self, message: str = "Select a file to inspect its preview.") -> None:
        self.image = QImage()
        self.image_label.clear()
        self.image_label.setText(message)
        self.metadata.setText("No file selected")
        self.technical.setText("")
        self.enlarge_button.setEnabled(False)

    def loading(self, item: dict, *, similar: bool) -> None:
        self.clear("Loading this file’s read-only preview…")
        primary, technical = review_metadata(item, similar=similar)
        self.metadata.setText(primary)
        self.technical.setText(technical)

    def loaded(self, image: QImage, error: str) -> None:
        self.image = QImage() if error else image
        self.image_label.clear()
        self.enlarge_button.setEnabled(not self.image.isNull())
        if self.image.isNull():
            self.image_label.setText("Preview unavailable for this file.\nNo other image has been substituted.")
            self.image_label.setToolTip(error or "The selected preview could not be decoded.")
        else:
            self.image_label.setToolTip("Read-only preview. Enlarge for fit, zoom and pan controls.")
            self._render()

    def _render(self) -> None:
        if not self.image.isNull():
            size = self.image_label.contentsRect().size()
            self.image_label.setPixmap(QPixmap.fromImage(self.image).scaled(
                size, Qt.KeepAspectRatio, Qt.SmoothTransformation))

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._render()
