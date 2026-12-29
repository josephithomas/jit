"""Dockable Titus Recovery Assistant Chatbot panel with scrollable history & quick actions."""

from __future__ import annotations

from typing import Callable, List

from PyQt6.QtCore import Qt, QThread, QTimer, pyqtSignal
from PyQt6.QtGui import QKeyEvent
from PyQt6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ..core.chatbot_service import ChatAction, ChatReply, RecoveryChatbotService, RecoveryContext


class _ChatWorker(QThread):
    replied = pyqtSignal(object)  # ChatReply

    def __init__(self, service: RecoveryChatbotService, message: str, context: RecoveryContext, parent=None):
        super().__init__(parent)
        self.service = service
        self.message = message
        self.context = context

    def run(self) -> None:
        reply = self.service.ask(self.message, self.context)
        self.replied.emit(reply)


class _ComposerInput(QPlainTextEdit):
    submit_requested = pyqtSignal()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and not (
            event.modifiers() & Qt.KeyboardModifier.ShiftModifier
        ):
            event.accept()
            self.submit_requested.emit()
            return
        super().keyPressEvent(event)


class ChatbotPanel(QFrame):
    """Built-in AI Recovery Assistant sidebar with scrollable chat feed and UI action chips."""

    ui_action_triggered = pyqtSignal(str, dict)
    provider_status_changed = pyqtSignal(str)

    def __init__(self, context_provider: Callable[[], RecoveryContext], parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("ChatbotPanel")
        self.setMinimumWidth(290)
        self._context_provider = context_provider
        self._service = RecoveryChatbotService(enable_remote_llm=True)
        self._worker: _ChatWorker | None = None

        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(8)

        # Header
        header = QHBoxLayout()
        title_box = QVBoxLayout()
        title_box.setSpacing(1)
        title = QLabel("TITUS RECOVERY ASSISTANT")
        title.setObjectName("SectionHeader")
        title_box.addWidget(title)

        self.provider_lbl = QLabel(self._service.active_provider_label())
        self.provider_lbl.setStyleSheet("font-size: 11px; color: #94a3b8;")
        title_box.addWidget(self.provider_lbl)
        header.addLayout(title_box)
        header.addStretch(1)

        self.clear_btn = QPushButton("Clear")
        self.clear_btn.setToolTip("Clear conversation history")
        self.clear_btn.clicked.connect(self._clear_chat)
        header.addWidget(self.clear_btn)
        root.addLayout(header)

        # Quick Prompt Chips
        chips_row1 = QHBoxLayout()
        chips_row1.setSpacing(4)
        for label, prompt in (
            ("Summarize", "Summarize my scan results"),
            ("Safety Check", "Is my destination folder safe?"),
            ("Validated", "Show validated files"),
        ):
            btn = QPushButton(label)
            btn.setStyleSheet("padding: 4px 8px; font-size: 11px;")
            btn.clicked.connect(lambda _=False, p=prompt: self.send_message(p))
            chips_row1.addWidget(btn)
        root.addLayout(chips_row1)

        chips_row2 = QHBoxLayout()
        chips_row2.setSpacing(4)
        for label, prompt in (
            ("SSD TRIM?", "Why are files missing on SSD TRIM?"),
            ("Inspect File", "Inspect the selected file"),
            ("Demo Image", "Create a demo disk image"),
        ):
            btn = QPushButton(label)
            btn.setStyleSheet("padding: 4px 8px; font-size: 11px;")
            btn.clicked.connect(lambda _=False, p=prompt: self.send_message(p))
            chips_row2.addWidget(btn)
        root.addLayout(chips_row2)

        # Scrollable Chat Feed (with explicit vertical scrollbar)
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)

        self.feed_widget = QWidget()
        self.feed_layout = QVBoxLayout(self.feed_widget)
        self.feed_layout.setContentsMargins(6, 6, 6, 6)
        self.feed_layout.setSpacing(8)
        self.feed_layout.addStretch(1)
        self.scroll_area.setWidget(self.feed_widget)
        root.addWidget(self.scroll_area, 1)

        # Composer
        composer_row = QHBoxLayout()
        composer_row.setSpacing(6)
        self.input_box = _ComposerInput()
        self.input_box.setPlaceholderText("Ask Titus Recovery Assistant... (Enter to send)")
        self.input_box.setFixedHeight(64)
        self.input_box.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.input_box.submit_requested.connect(self._on_send_clicked)
        composer_row.addWidget(self.input_box, 1)

        self.send_btn = QPushButton("Send")
        self.send_btn.setObjectName("PrimaryBtn")
        self.send_btn.setFixedHeight(64)
        self.send_btn.clicked.connect(self._on_send_clicked)
        composer_row.addWidget(self.send_btn)
        root.addLayout(composer_row)

        self._append_welcome()

    def provider_label(self) -> str:
        return self._service.active_provider_label()

    def _append_welcome(self) -> None:
        self._add_message_card(
            sender="Titus Assistant",
            text=(
                "Welcome to **Titus Recovery Software** (powered by `sudo-py-dev/reclaim`).\n"
                "Pick a drive or open a `.img`/`.dd` file to scan, or ask me about file validation, "
                "destination drive safety, SSD TRIM, or filtering results."
            ),
            is_user=False,
        )

    def _clear_chat(self) -> None:
        self._service.reset()
        while self.feed_layout.count() > 1:
            item = self.feed_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        self._append_welcome()

    def _on_send_clicked(self) -> None:
        text = self.input_box.toPlainText().strip()
        if not text:
            return
        self.input_box.clear()
        self.send_message(text)

    def send_message(self, text: str) -> None:
        if self._worker is not None and self._worker.isRunning():
            return
        self._add_message_card(sender="You", text=text, is_user=True)
        self.send_btn.setEnabled(False)
        self.send_btn.setText("...")

        ctx = self._context_provider()
        self._worker = _ChatWorker(self._service, text, ctx, self)
        self._worker.replied.connect(self._on_reply_received)
        self._worker.start()

    def _on_reply_received(self, reply: ChatReply) -> None:
        self.send_btn.setEnabled(True)
        self.send_btn.setText("Send")
        self.provider_lbl.setText(reply.provider)
        self.provider_status_changed.emit(reply.provider)
        self._add_message_card(
            sender=f"Titus Assistant ({reply.provider})",
            text=reply.text,
            is_user=False,
            actions=reply.actions,
        )

    def _add_message_card(
        self,
        sender: str,
        text: str,
        is_user: bool,
        actions: List[ChatAction] | None = None,
    ) -> None:
        card = QFrame()
        if is_user:
            card.setStyleSheet(
                "QFrame { background-color: #172554; border: 1px solid #2563eb; border-radius: 8px; padding: 6px; }"
            )
        else:
            card.setStyleSheet(
                "QFrame { background-color: #111827; border: 1px solid #243047; border-radius: 8px; padding: 6px; }"
            )

        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(8, 6, 8, 6)
        card_layout.setSpacing(5)

        who = QLabel(sender)
        who.setStyleSheet(
            "font-size: 10px; font-weight: 700; color: #93c5fd; border: none; background: transparent;"
            if not is_user
            else "font-size: 10px; font-weight: 700; color: #bfdbfe; border: none; background: transparent;"
        )
        card_layout.addWidget(who)

        import html as _html
        import re as _re

        escaped = _html.escape(text)
        escaped = _re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", escaped)
        escaped = _re.sub(
            r"`([^`]+)`",
            r"<code style='background-color:#1e293b;padding:1px 4px;border-radius:3px;'>\1</code>",
            escaped,
        )
        escaped = escaped.replace("\n", "<br/>")

        body = QLabel(escaped)
        body.setTextFormat(Qt.TextFormat.RichText)
        body.setWordWrap(True)
        body.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        body.setStyleSheet("font-size: 12px; border: none; background: transparent;")
        card_layout.addWidget(body)

        if actions:
            act_row = QHBoxLayout()
            act_row.setSpacing(4)
            for act in actions:
                abtn = QPushButton(act.label)
                abtn.setStyleSheet("padding: 3px 8px; font-size: 11px; background-color: #1e3a8a; border-color: #3b82f6;")
                abtn.clicked.connect(
                    lambda _=False, aid=act.action_id, p=act.payload: self.ui_action_triggered.emit(aid, p)
                )
                act_row.addWidget(abtn)
            act_row.addStretch(1)
            card_layout.addLayout(act_row)

        insert_pos = max(0, self.feed_layout.count() - 1)
        self.feed_layout.insertWidget(insert_pos, card)
        QTimer.singleShot(30, self._scroll_to_bottom)

    def _scroll_to_bottom(self) -> None:
        bar = self.scroll_area.verticalScrollBar()
        if bar is not None:
            bar.setValue(bar.maximum())
