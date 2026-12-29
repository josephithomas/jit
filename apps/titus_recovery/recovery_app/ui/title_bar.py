"""Custom branded Title Bar for Titus Recovery Software."""

from __future__ import annotations

from PyQt6.QtCore import Qt, QPoint, pyqtSignal
from PyQt6.QtGui import QMouseEvent
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QWidget

from .assets import get_app_pixmap


class TitusTitleBar(QWidget):
    """Branded desktop Title Bar with engine badge, source pill, quick actions, and window controls."""

    toggle_chatbot_requested = pyqtSignal()
    toggle_theme_requested = pyqtSignal()
    admin_relaunch_requested = pyqtSignal()
    help_requested = pyqtSignal()
    minimize_requested = pyqtSignal()
    maximize_restore_requested = pyqtSignal()
    close_requested = pyqtSignal()

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("TitusTitleBar")
        self.setFixedHeight(40)
        self._drag_pos: QPoint | None = None

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 4, 8, 4)
        layout.setSpacing(8)

        # App Icon
        self.icon_label = QLabel()
        self.icon_label.setPixmap(get_app_pixmap(22))
        self.icon_label.setFixedSize(22, 22)
        layout.addWidget(self.icon_label)

        # Branded Title
        self.title_label = QLabel("Titus Recovery Software")
        self.title_label.setObjectName("TitleBarTitle")
        layout.addWidget(self.title_label)

        # Reclaim Engine Badge
        self.engine_badge = QLabel("Reclaim Engine")
        self.engine_badge.setObjectName("TitleBarBadge")
        layout.addWidget(self.engine_badge)

        # Active Source Pill
        self.source_pill = QLabel("No source selected")
        self.source_pill.setObjectName("TitleBarSource")
        layout.addWidget(self.source_pill)

        layout.addStretch(1)

        # Admin Elevation Button / Badge
        self.admin_btn = QPushButton("Run as Admin")
        self.admin_btn.setObjectName("TitleToolBtn")
        self.admin_btn.setToolTip("Restart Titus Recovery Software with Administrator access for raw drives")
        self.admin_btn.clicked.connect(self.admin_relaunch_requested.emit)
        layout.addWidget(self.admin_btn)

        # Quick Title-Bar Actions
        self.theme_btn = QPushButton("Theme")
        self.theme_btn.setObjectName("TitleToolBtn")
        self.theme_btn.setToolTip("Switch Dark / Light theme")
        self.theme_btn.clicked.connect(self.toggle_theme_requested.emit)
        layout.addWidget(self.theme_btn)

        self.chatbot_btn = QPushButton("AI Chatbot")
        self.chatbot_btn.setObjectName("TitleToolBtn")
        self.chatbot_btn.setCheckable(True)
        self.chatbot_btn.setChecked(True)
        self.chatbot_btn.setToolTip("Toggle Titus Recovery Assistant (Ctrl+B)")
        self.chatbot_btn.clicked.connect(self.toggle_chatbot_requested.emit)
        layout.addWidget(self.chatbot_btn)

        self.help_btn = QPushButton("?")
        self.help_btn.setObjectName("TitleToolBtn")
        self.help_btn.setToolTip("Recovery Safety & About")
        self.help_btn.clicked.connect(self.help_requested.emit)
        layout.addWidget(self.help_btn)

        # Window Controls
        self.min_btn = QPushButton("—")
        self.min_btn.setObjectName("WinCtrlBtn")
        self.min_btn.setToolTip("Minimize")
        self.min_btn.clicked.connect(self.minimize_requested.emit)
        layout.addWidget(self.min_btn)

        self.max_btn = QPushButton("▢")
        self.max_btn.setObjectName("WinCtrlBtn")
        self.max_btn.setToolTip("Maximize / Restore")
        self.max_btn.clicked.connect(self.maximize_restore_requested.emit)
        layout.addWidget(self.max_btn)

        self.close_btn = QPushButton("✕")
        self.close_btn.setObjectName("WinCloseBtn")
        self.close_btn.setToolTip("Close Titus Recovery Software")
        self.close_btn.clicked.connect(self.close_requested.emit)
        layout.addWidget(self.close_btn)

    def set_engine_label(self, text: str) -> None:
        self.engine_badge.setText(text)

    def set_source_label(self, text: str) -> None:
        self.source_pill.setText(text if text else "No source selected")

    def set_admin_state(self, elevated: bool) -> None:
        if elevated:
            self.admin_btn.setText("Admin Active")
            self.admin_btn.setEnabled(False)
            self.admin_btn.setToolTip("Running with Administrator / root privileges for raw drive scanning")
        else:
            self.admin_btn.setText("Run as Admin")
            self.admin_btn.setEnabled(True)
            self.admin_btn.setToolTip("Restart Titus Recovery Software as Administrator to scan raw drives")

    def set_maximized_state(self, is_maximized: bool) -> None:
        self.max_btn.setText("❐" if is_maximized else "▢")

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            win = self.window()
            if win is not None and not win.isMaximized():
                self._drag_pos = event.globalPosition().toPoint() - win.frameGeometry().topLeft()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._drag_pos is not None and (event.buttons() & Qt.MouseButton.LeftButton):
            win = self.window()
            if win is not None and not win.isMaximized():
                win.move(event.globalPosition().toPoint() - self._drag_pos)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        self._drag_pos = None
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.maximize_restore_requested.emit()
        super().mouseDoubleClickEvent(event)
