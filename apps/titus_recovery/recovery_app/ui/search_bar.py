"""Search & Filter Bar for Titus Recovery Software."""

from __future__ import annotations

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QWidget,
)

from ..core.models import FILE_CATEGORIES, SearchQuery


class SearchFilterBar(QWidget):
    """Dedicated Search Bar with category, validation confidence, size, and sort controls."""

    query_changed = pyqtSignal(object)  # emits SearchQuery

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("SearchFilterBar")
        self.setFixedHeight(44)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 6, 10, 6)
        layout.setSpacing(8)

        search_lbl = QLabel("Search:")
        layout.addWidget(search_lbl)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Filter by filename, extension (pdf, jpg, wav), offset (0x...), or validation...")
        self.search_input.setClearButtonEnabled(True)
        self.search_input.setMinimumWidth(200)
        self.search_input.textChanged.connect(self._emit_query)
        layout.addWidget(self.search_input, 2)

        self.category_combo = QComboBox()
        for cat in FILE_CATEGORIES:
            self.category_combo.addItem(cat)
        self.category_combo.setToolTip("Filter by file category")
        self.category_combo.currentIndexChanged.connect(self._emit_query)
        layout.addWidget(self.category_combo)

        self.validation_combo = QComboBox()
        self.validation_combo.addItem("All Confidence", "ALL")
        self.validation_combo.addItem("Intact Only", "INTACT")
        self.validation_combo.addItem("Validated Only", "VALIDATED")
        self.validation_combo.addItem("Image Decoded", "ImageDecoded")
        self.validation_combo.addItem("NTFS Checked", "MetadataChecked")
        self.validation_combo.addItem("Structure Checked", "StructureChecked")
        self.validation_combo.addItem("Unverified", "Unverified")
        self.validation_combo.setToolTip("Filter by validation confidence and byte integrity")
        self.validation_combo.currentIndexChanged.connect(self._emit_query)
        layout.addWidget(self.validation_combo)

        self.min_size_combo = QComboBox()
        self.min_size_combo.addItem("Any Size", 0)
        self.min_size_combo.addItem(">= 4 KiB", 4096)
        self.min_size_combo.addItem(">= 64 KiB", 64 * 1024)
        self.min_size_combo.addItem(">= 1 MiB", 1024 * 1024)
        self.min_size_combo.setToolTip("Minimum file size filter")
        self.min_size_combo.currentIndexChanged.connect(self._emit_query)
        layout.addWidget(self.min_size_combo)

        self.useful_only_chk = QCheckBox("Hide DLLs && <4 KiB")
        self.useful_only_chk.setChecked(True)
        self.useful_only_chk.setToolTip("Hide OS DLL/OLE binaries (e.g. api-ms-win-core-*.dll) and tiny fragments smaller than 4 KiB")
        self.useful_only_chk.stateChanged.connect(self._emit_query)
        layout.addWidget(self.useful_only_chk)

        self.hide_damaged_chk = QCheckBox("Hide TRIM/Corrupt")
        self.hide_damaged_chk.setChecked(True)
        self.hide_damaged_chk.setToolTip("Hide deleted files whose disk sectors are all 0x00 (SSD TRIM) or overwritten")
        self.hide_damaged_chk.stateChanged.connect(self._emit_query)
        layout.addWidget(self.hide_damaged_chk)

        self.sort_combo = QComboBox()
        self.sort_combo.addItem("Sort: Exact Files First", "exact_first")
        self.sort_combo.addItem("Sort: Offset", "offset")
        self.sort_combo.addItem("Sort: Size (Largest)", "size_desc")
        self.sort_combo.addItem("Sort: Size (Smallest)", "size_asc")
        self.sort_combo.addItem("Sort: Name", "name")
        self.sort_combo.addItem("Sort: Type", "kind")
        self.sort_combo.addItem("Sort: Confidence", "confidence")
        self.sort_combo.currentIndexChanged.connect(self._emit_query)
        layout.addWidget(self.sort_combo)

        self.clear_btn = QPushButton("Reset")
        self.clear_btn.setToolTip("Clear all search and filter criteria (show all files including DLLs & TRIMmed)")
        self.clear_btn.clicked.connect(self.reset_filters)
        layout.addWidget(self.clear_btn)

        self.match_badge = QLabel("Showing 0 / 0")
        self.match_badge.setObjectName("BadgeCount")
        layout.addWidget(self.match_badge)

    def current_query(self) -> SearchQuery:
        return SearchQuery(
            text=self.search_input.text(),
            category_index=self.category_combo.currentIndex(),
            validation_filter=str(self.validation_combo.currentData() or "ALL"),
            min_size_bytes=int(self.min_size_combo.currentData() or 0),
            sort_by=str(self.sort_combo.currentData() or "exact_first"),
            hide_system_and_tiny=self.useful_only_chk.isChecked(),
            hide_damaged=self.hide_damaged_chk.isChecked(),
        )

    def set_category_index(self, idx: int) -> None:
        if 0 <= idx < self.category_combo.count():
            self.category_combo.setCurrentIndex(idx)

    def set_validation_filter(self, val: str) -> None:
        idx = self.validation_combo.findData(val)
        if idx >= 0:
            self.validation_combo.setCurrentIndex(idx)

    def reset_filters(self) -> None:
        self.search_input.blockSignals(True)
        self.category_combo.blockSignals(True)
        self.validation_combo.blockSignals(True)
        self.min_size_combo.blockSignals(True)
        self.sort_combo.blockSignals(True)
        self.useful_only_chk.blockSignals(True)
        self.hide_damaged_chk.blockSignals(True)

        self.search_input.clear()
        self.category_combo.setCurrentIndex(0)
        self.validation_combo.setCurrentIndex(0)
        self.min_size_combo.setCurrentIndex(0)
        self.sort_combo.setCurrentIndex(0)
        self.useful_only_chk.setChecked(False)
        self.hide_damaged_chk.setChecked(False)

        self.search_input.blockSignals(False)
        self.category_combo.blockSignals(False)
        self.validation_combo.blockSignals(False)
        self.min_size_combo.blockSignals(False)
        self.sort_combo.blockSignals(False)
        self.useful_only_chk.blockSignals(False)
        self.hide_damaged_chk.blockSignals(False)
        self._emit_query()

    def update_match_counts(self, shown: int, total: int) -> None:
        self.match_badge.setText(f"Showing {shown} / {total}")

    def focus_search(self) -> None:
        self.search_input.setFocus()
        self.search_input.selectAll()

    def _emit_query(self) -> None:
        self.query_changed.emit(self.current_query())
