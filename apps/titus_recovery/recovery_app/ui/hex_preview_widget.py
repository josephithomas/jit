"""Tabbed Preview, Hex Sector Inspector, and File Metadata panel with scrollbars."""

from __future__ import annotations

from datetime import datetime, timezone
import os
from typing import Optional

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont, QPixmap
from PyQt6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ..core.models import FoundFile, format_bytes
from ..core.python_carver import format_hex_dump, read_sector_bytes


class HexPreviewWidget(QFrame):
    """Bottom inspector offering Visual/Text Preview, Hex Sector Viewer, and File Metadata."""

    def __init__(self, parent: QWidget | None = None, inspect_fn=None):
        super().__init__(parent)
        self.setObjectName("InspectorPanel")
        self._source_path: str = ""
        self._current_item: Optional[FoundFile] = None
        self._current_offset: int = 0
        self._sector_bytes: int = 512
        self._inspect_fn = inspect_fn or read_sector_bytes

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 6, 8, 8)
        layout.setSpacing(6)

        header_row = QHBoxLayout()
        title = QLabel("FILE PREVIEW & SECTOR HEX INSPECTOR")
        title.setObjectName("SectionHeader")
        header_row.addWidget(title)
        header_row.addStretch(1)

        self.inspector_summary = QLabel("Select a recovered file to inspect preview, sectors, and metadata")
        header_row.addWidget(self.inspector_summary)
        layout.addLayout(header_row)

        self.tabs = QTabWidget()

        # Tab 1: Visual / Text Preview with explicit scrollbars
        self.preview_scroll = QScrollArea()
        self.preview_scroll.setWidgetResizable(True)
        self.preview_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.preview_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)

        self.preview_container = QWidget()
        self.preview_container.setObjectName("PreviewContainer")
        preview_layout = QVBoxLayout(self.preview_container)
        preview_layout.setContentsMargins(10, 10, 10, 10)
        self.preview_label = QLabel("No file selected.")
        self.preview_label.setObjectName("PreviewLabel")
        self.preview_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview_label.setWordWrap(True)
        self.preview_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        preview_layout.addWidget(self.preview_label)
        self.preview_scroll.setWidget(self.preview_container)
        self.tabs.addTab(self.preview_scroll, "Preview")

        # Tab 2: Hex Sector Viewer with navigation + scrollbars
        hex_tab = QWidget()
        hex_layout = QVBoxLayout(hex_tab)
        hex_layout.setContentsMargins(6, 6, 6, 6)
        hex_layout.setSpacing(6)

        nav_row = QHBoxLayout()
        self.prev_sector_btn = QPushButton("◀ Prev Sector")
        self.prev_sector_btn.clicked.connect(self._prev_sector)
        nav_row.addWidget(self.prev_sector_btn)

        self.next_sector_btn = QPushButton("Next Sector ▶")
        self.next_sector_btn.clicked.connect(self._next_sector)
        nav_row.addWidget(self.next_sector_btn)

        self.reset_sector_btn = QPushButton("File Start")
        self.reset_sector_btn.clicked.connect(self._reset_to_file_start)
        nav_row.addWidget(self.reset_sector_btn)

        self.window_size_combo = QComboBox()
        self.window_size_combo.addItem("512 B (1 Sector)", 512)
        self.window_size_combo.addItem("2 KiB (4 Sectors)", 2048)
        self.window_size_combo.addItem("4 KiB (8 Sectors)", 4096)
        self.window_size_combo.currentIndexChanged.connect(self._on_window_size_changed)
        nav_row.addWidget(self.window_size_combo)

        self.offset_lbl = QLabel("Offset: 0x00000000")
        nav_row.addStretch(1)
        nav_row.addWidget(self.offset_lbl)
        hex_layout.addLayout(nav_row)

        self.hex_view = QPlainTextEdit()
        self.hex_view.setReadOnly(True)
        self.hex_view.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.hex_view.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
        self.hex_view.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        mono = QFont("Consolas, DejaVu Sans Mono, monospace")
        mono.setPointSize(10)
        self.hex_view.setFont(mono)
        hex_layout.addWidget(self.hex_view)
        self.tabs.addTab(hex_tab, "Hex Sector View")

        # Tab 3: Details & NTFS Metadata
        self.details_view = QPlainTextEdit()
        self.details_view.setReadOnly(True)
        self.details_view.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.details_view.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.details_view.setFont(mono)
        self.tabs.addTab(self.details_view, "Details & NTFS Metadata")

        layout.addWidget(self.tabs)

    def clear(self) -> None:
        self._current_item = None
        self.inspector_summary.setText("Select a recovered file to inspect preview, sectors, and metadata")
        self.preview_label.setPixmap(QPixmap())
        self.preview_label.setText("No file selected.")
        self.hex_view.setPlainText("")
        self.details_view.setPlainText("")
        self.offset_lbl.setText("Offset: 0x00000000")

    def show_hex_tab(self) -> None:
        self.tabs.setCurrentIndex(1)

    def inspect_item(self, source_path: str, item: FoundFile) -> None:
        self._source_path = source_path
        self._current_item = item
        self._current_offset = item.offset
        self.inspector_summary.setText(
            f"{item.display_name} • {format_bytes(item.size)} • {item.validation.label}"
        )
        self._render_preview(source_path, item)
        self._render_hex()
        self._render_details(item)

    def _source_accessible(self, source_path: str) -> bool:
        if not source_path:
            return False
        if source_path.startswith("\\\\.\\") or source_path.startswith("\\\\?\\") or source_path.startswith("/dev/"):
            return True
        return os.path.exists(source_path)

    def _read_bytes(self, source_path: str, offset: int, length: int, item: Optional[FoundFile] = None) -> bytes:
        if item is not None and item.resident_data is not None:
            rel = max(0, offset - item.offset)
            return item.resident_data[rel:rel + length]
        return self._inspect_fn(source_path, offset, length)

    def _render_preview(self, source_path: str, item: FoundFile) -> None:
        self.preview_label.setPixmap(QPixmap())
        if item.resident_data is None and not self._source_accessible(source_path):
            self.preview_label.setText("Source not accessible for direct preview.")
            return

        kind = item.kind.lower()
        try:
            if kind in ("png", "jpg", "jpeg", "gif", "bmp", "webp", "ico") and item.size <= 16 * 1024 * 1024:
                raw = self._read_bytes(source_path, item.offset, item.size, item)
                pix = QPixmap()
                if pix.loadFromData(raw):
                    scaled = pix.scaled(420, 220, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
                    self.preview_label.setPixmap(scaled)
                    return
                self.preview_label.setText(f"Could not decode {kind.upper()} preview cleanly (may be partial/unverified).")
                return

            if kind in ("txt", "csv", "json", "xml", "md", "html", "log", "pdf"):
                sample = self._read_bytes(source_path, item.offset, min(4096, item.size), item)
                text = sample.decode("utf-8", errors="replace")
                self.preview_label.setText(text[:1500])
                return

            sample = self._read_bytes(source_path, item.offset, min(128, item.size), item)
            hex_sig = " ".join(f"{b:02X}" for b in sample[:16])
            is_all_zero = bool(sample) and all(b == 0 for b in sample)
            notes: list[str] = []
            if item.integrity == "trimmed" or is_all_zero:
                notes.append("WARNING: Sectors on disk read all 0x00 bytes (SSD TRIM wiped). Recovering this file will produce a non-working zeroed file.")
            elif item.integrity == "overwritten":
                notes.append(f"WARNING: Disk sectors do not match a valid .{kind} header (clusters were overwritten).")
            if kind == "dll":
                notes.append("Note: .DLL files are shared libraries, not standalone runnable programs (.exe).")
            note_block = ("\n\n" + "\n".join(notes)) if notes else "\n\nUse the Hex Sector View tab for full byte inspection, or Recover Selected to open externally."
            folder_line = f"Folder: {item.folder_path}\n" if item.folder_path else ""
            self.preview_label.setText(
                f"{item.display_name}\n"
                f"{folder_line}"
                f"Type: {kind.upper()} ({item.category}) • Integrity: {item.integrity_label}\n"
                f"Size: {format_bytes(item.size)} at {item.offset_hex}\n"
                f"Header bytes: {hex_sig}"
                f"{note_block}"
            )
        except OSError as exc:
            self.preview_label.setText(f"Preview unavailable: {exc}")

    def _render_hex(self) -> None:
        self.offset_lbl.setText(f"Offset: 0x{self._current_offset:08X} ({self._current_offset:,} B)")
        if (self._current_item is None or self._current_item.resident_data is None) and not self._source_accessible(self._source_path):
            self.hex_view.setPlainText("(source path unavailable for direct sector read)")
            return
        try:
            data = self._read_bytes(self._source_path, self._current_offset, self._sector_bytes, self._current_item)
            self.hex_view.setPlainText(format_hex_dump(data, base_offset=self._current_offset))
        except OSError as exc:
            self.hex_view.setPlainText(f"Sector read error: {exc}")

    def _render_details(self, item: FoundFile) -> None:
        lines = [
            f"Name:            {item.display_name}",
            f"Original Name:   {item.original_name or '(carved by content signature)'}",
            f"Original Folder: {item.folder_path or '(root or raw carved)'}",
            f"Extension:       .{item.kind}",
            f"Category:        {item.category}",
            f"Integrity:       {item.integrity_label}",
            f"Validation:      {item.validation.label} ({item.validation.value})",
            f"Layout:          {item.fragmentation_label}",
            f"Offset:          {item.offset_hex} ({item.offset:,} bytes)",
            f"Size:            {format_bytes(item.size)} ({item.size:,} bytes)",
            f"Recovered To:    {item.recovered_path or '(not yet recovered)'}",
        ]
        if item.extents:
            lines.append(f"Extents ({len(item.extents)}):   {item.extents[:10]}")
        if item.ntfs:
            def _fmt_ts(ts: Optional[int]) -> str:
                if ts is None:
                    return "N/A"
                return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

            lines.extend([
                "",
                "--- NTFS Metadata ---",
                f"MFT Record:      #{item.ntfs.record_number} (seq {item.ntfs.sequence_number})",
                f"Created:         {_fmt_ts(item.ntfs.created)}",
                f"Modified:        {_fmt_ts(item.ntfs.modified)}",
                f"Record Changed:  {_fmt_ts(item.ntfs.record_changed)}",
                f"Accessed:        {_fmt_ts(item.ntfs.accessed)}",
            ])
        self.details_view.setPlainText("\n".join(lines))

    def _prev_sector(self) -> None:
        self._current_offset = max(0, self._current_offset - self._sector_bytes)
        self._render_hex()

    def _next_sector(self) -> None:
        self._current_offset += self._sector_bytes
        self._render_hex()

    def _reset_to_file_start(self) -> None:
        if self._current_item is not None:
            self._current_offset = self._current_item.offset
            self._render_hex()

    def _on_window_size_changed(self) -> None:
        self._sector_bytes = int(self.window_size_combo.currentData() or 512)
        self._render_hex()
