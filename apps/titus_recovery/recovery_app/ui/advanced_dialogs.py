"""Dialogs for Non-Destructive Disk Imaging, Virtual RAID Assembly, and Partition/Backup Header Probe."""

from __future__ import annotations

import os
import threading
from typing import List, Optional

from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtWidgets import (
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..core.disk_imager import DiskImageReport, create_sector_image
from ..core.models import format_bytes
from ..core.virtual_raid import RaidConfig, RaidLevel, VirtualRaidReader


class _ImageWorker(QThread):
    progress = pyqtSignal(int, int, int)  # copied, total, bad_sectors
    finished_image = pyqtSignal(object, str)  # DiskImageReport | None, error

    def __init__(self, source: str, dest: str, block_size: int, parent=None):
        super().__init__(parent)
        self.source = source
        self.dest = dest
        self.block_size = block_size
        self.cancel_event = threading.Event()

    def stop(self) -> None:
        self.cancel_event.set()

    def run(self) -> None:
        try:
            rep = create_sector_image(
                source_path=self.source,
                dest_image_path=self.dest,
                block_size=self.block_size,
                cancel_event=self.cancel_event,
                progress_cb=lambda c, t, b: self.progress.emit(c, t, b),
            )
            self.finished_image.emit(rep, "")
        except Exception as exc:
            self.finished_image.emit(None, str(exc))


class DiskImagerDialog(QDialog):
    """Non-destructive sector-by-sector disk imager with bad-sector skip/retry."""

    image_created = pyqtSignal(str)

    def __init__(self, default_source: str = "", parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle("Non-Destructive Disk Imager (Sector-by-Sector)")
        self.resize(560, 340)
        self._worker: Optional[_ImageWorker] = None

        layout = QVBoxLayout(self)
        info = QLabel(
            "Clones a drive or unstable partition sector-by-sector into a raw .img file.\n"
            "Unreadable sectors are retried individually and zero-filled without stalling or altering the source."
        )
        info.setWordWrap(True)
        layout.addWidget(info)

        form = QFormLayout()
        self.source_edit = QLineEdit(default_source)
        form.addRow("Source Drive / File:", self.source_edit)

        dest_row = QHBoxLayout()
        self.dest_edit = QLineEdit(os.path.join(os.path.expanduser("~"), "titus_clone.img"))
        dest_row.addWidget(self.dest_edit, 1)
        browse_btn = QPushButton("Browse...")
        browse_btn.clicked.connect(self._browse_dest)
        dest_row.addWidget(browse_btn)
        form.addRow("Destination .img:", dest_row)

        self.block_combo = QComboBox()
        self.block_combo.addItem("64 KiB (Fast)", 65536)
        self.block_combo.addItem("4 KiB (Cautious)", 4096)
        self.block_combo.addItem("512 B (Strict Sector)", 512)
        form.addRow("Read Pass Size:", self.block_combo)
        layout.addLayout(form)

        self.progress_bar = QProgressBar()
        layout.addWidget(self.progress_bar)

        self.status_lbl = QLabel("Ready to clone read-only.")
        self.status_lbl.setWordWrap(True)
        layout.addWidget(self.status_lbl)

        btn_row = QHBoxLayout()
        btn_row.addStretch(1)
        self.start_btn = QPushButton("Start Imaging")
        self.start_btn.setObjectName("PrimaryBtn")
        self.start_btn.clicked.connect(self._start)
        btn_row.addWidget(self.start_btn)

        self.stop_btn = QPushButton("Stop")
        self.stop_btn.setEnabled(False)
        self.stop_btn.clicked.connect(self._stop)
        btn_row.addWidget(self.stop_btn)

        close_btn = QPushButton("Close")
        close_btn.clicked.connect(self.close)
        btn_row.addWidget(close_btn)
        layout.addLayout(btn_row)

    def _browse_dest(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Save Raw Disk Image",
            self.dest_edit.text() or os.path.expanduser("~"),
            "Raw Disk Image (*.img *.dd);;All Files (*)",
        )
        if path:
            self.dest_edit.setText(path)

    def _start(self) -> None:
        src = self.source_edit.text().strip()
        dst = self.dest_edit.text().strip()
        if not src or not dst:
            QMessageBox.warning(self, "Missing Path", "Specify both a source path and destination .img path.")
            return
        self.start_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)
        self.progress_bar.setValue(0)
        self._worker = _ImageWorker(src, dst, int(self.block_combo.currentData() or 65536), self)
        self._worker.progress.connect(self._on_progress)
        self._worker.finished_image.connect(self._on_finished)
        self._worker.start()

    def _stop(self) -> None:
        if self._worker and self._worker.isRunning():
            self._worker.stop()

    def _on_progress(self, copied: int, total: int, bad: int) -> None:
        if total > 0:
            self.progress_bar.setValue(min(100, int((copied * 100) / total)))
        self.status_lbl.setText(f"Copied {format_bytes(copied)} | Bad sectors skipped: {bad}")

    def _on_finished(self, rep: Optional[DiskImageReport], error: str) -> None:
        self.start_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        if error:
            QMessageBox.critical(self, "Imaging Error", error)
            return
        assert rep is not None
        self.progress_bar.setValue(100)
        self.status_lbl.setText(
            f"Done in {rep.elapsed_seconds:.2f}s • {format_bytes(rep.bytes_copied)} • "
            f"Bad sectors: {len(rep.bad_sectors)} • Zero/TRIM ratio: {rep.zero_ratio_percent:.1f}%"
        )
        self.image_created.emit(rep.dest_image_path)


class _RaidWorker(QThread):
    progress = pyqtSignal(int, int)
    finished_raid = pyqtSignal(str, str)  # output_path, error

    def __init__(self, config: RaidConfig, output_path: str, parent=None):
        super().__init__(parent)
        self.config = config
        self.output_path = output_path
        self.cancel_event = threading.Event()

    def run(self) -> None:
        try:
            with VirtualRaidReader(self.config) as reader:
                out = reader.materialize_image(
                    self.output_path,
                    cancel_event=self.cancel_event,
                    progress_cb=lambda c, t: self.progress.emit(c, t),
                )
            self.finished_raid.emit(out, "")
        except Exception as exc:
            self.finished_raid.emit("", str(exc))


class VirtualRaidDialog(QDialog):
    """Virtual RAID-0 / JBOD / RAID-1 / RAID-5 (XOR degraded) array assembly dialog."""

    raid_assembled = pyqtSignal(str)

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle("Virtual RAID Assembly & Reconstruction")
        self.resize(580, 420)
        self._worker: Optional[_RaidWorker] = None

        layout = QVBoxLayout(self)
        note = QLabel(
            "Virtually reconstruct RAID-0, JBOD, RAID-1, or degraded RAID-5 arrays from member disk images "
            "without altering any source drives."
        )
        note.setWordWrap(True)
        layout.addWidget(note)

        form = QFormLayout()
        self.level_combo = QComboBox()
        for lvl in RaidLevel:
            self.level_combo.addItem(lvl.value, lvl)
        form.addRow("RAID Level:", self.level_combo)

        self.stripe_combo = QComboBox()
        for kb in (4, 16, 64, 128, 256):
            self.stripe_combo.addItem(f"{kb} KiB", kb * 1024)
        self.stripe_combo.setCurrentIndex(2)
        form.addRow("Stripe Size:", self.stripe_combo)
        layout.addLayout(form)

        layout.addWidget(QLabel("Array Members (in disk order):"))
        self.members_list = QListWidget()
        self.members_list.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        layout.addWidget(self.members_list, 1)

        m_btns = QHBoxLayout()
        add_btn = QPushButton("+ Add Disk Image...")
        add_btn.clicked.connect(self._add_member)
        m_btns.addWidget(add_btn)

        miss_btn = QPushButton("+ Add Missing Slot (RAID-5/1)")
        miss_btn.clicked.connect(self._add_missing)
        m_btns.addWidget(miss_btn)

        rem_btn = QPushButton("Remove Selected")
        rem_btn.clicked.connect(self._remove_selected)
        m_btns.addWidget(rem_btn)
        m_btns.addStretch(1)
        layout.addLayout(m_btns)

        out_row = QHBoxLayout()
        out_row.addWidget(QLabel("Virtual Output .img:"))
        self.out_edit = QLineEdit(os.path.join(os.path.expanduser("~"), "titus_virtual_raid.img"))
        out_row.addWidget(self.out_edit, 1)
        layout.addLayout(out_row)

        self.progress_bar = QProgressBar()
        layout.addWidget(self.progress_bar)

        act_row = QHBoxLayout()
        act_row.addStretch(1)
        self.assemble_btn = QPushButton("Assemble & Mount Virtual Volume")
        self.assemble_btn.setObjectName("PrimaryBtn")
        self.assemble_btn.clicked.connect(self._assemble)
        act_row.addWidget(self.assemble_btn)

        close_btn = QPushButton("Close")
        close_btn.clicked.connect(self.close)
        act_row.addWidget(close_btn)
        layout.addLayout(act_row)

    def _add_member(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(
            self,
            "Select RAID Member Images",
            os.path.expanduser("~"),
            "Disk Images (*.img *.dd *.raw *.bin);;All Files (*)",
        )
        for p in paths:
            self.members_list.addItem(p)

    def _add_missing(self) -> None:
        self.members_list.addItem("<MISSING DRIVE>")

    def _remove_selected(self) -> None:
        row = self.members_list.currentRow()
        if row >= 0:
            self.members_list.takeItem(row)

    def _assemble(self) -> None:
        members: List[Optional[str]] = []
        for i in range(self.members_list.count()):
            txt = self.members_list.item(i).text()
            members.append(None if txt == "<MISSING DRIVE>" else txt)
        cfg = RaidConfig(
            level=self.level_combo.currentData(),
            members=members,
            stripe_size=int(self.stripe_combo.currentData() or 65536),
        )
        self.assemble_btn.setEnabled(False)
        self._worker = _RaidWorker(cfg, self.out_edit.text().strip(), self)
        self._worker.progress.connect(
            lambda c, t: self.progress_bar.setValue(min(100, int((c * 100) / max(1, t))))
        )
        self._worker.finished_raid.connect(self._on_done)
        self._worker.start()

    def _on_done(self, out_path: str, error: str) -> None:
        self.assemble_btn.setEnabled(True)
        if error:
            QMessageBox.critical(self, "Virtual RAID Error", error)
            return
        self.progress_bar.setValue(100)
        self.raid_assembled.emit(out_path)
        QMessageBox.information(self, "Virtual RAID Ready", f"Assembled virtual volume:\n{out_path}")


class PartitionProbeDialog(QDialog):
    """Displays MBR/GPT partition signatures, filesystem probe, and backup boot headers."""

    def __init__(self, probe_data: dict, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle("Partition & Backup Header Analyzer")
        self.resize(520, 320)
        layout = QVBoxLayout(self)

        view = QPlainTextEdit()
        view.setReadOnly(True)
        view.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        lines = [
            f"Source:              {probe_data.get('source', 'N/A')}",
            f"Detected Size:       {format_bytes(int(probe_data.get('size', 0)))}",
            f"Filesystem Header:   {probe_data.get('filesystem', 'Unrecognized')}",
            f"MBR Boot Signature:  {'Present (0x55AA)' if probe_data.get('mbr_signature') else 'Not found'}",
            f"Primary GPT Header:  {'Present (EFI PART)' if probe_data.get('primary_gpt') else 'Not found'}",
            f"Backup GPT Header:   {'Present (EFI PART at tail)' if probe_data.get('backup_gpt') else 'Not found'}",
            f"NTFS Backup Boot:    {'Present at tail' if probe_data.get('ntfs_backup_boot') else 'Not found'}",
        ]
        view.setPlainText("\n".join(lines))
        layout.addWidget(view)

        close_btn = QPushButton("Close")
        close_btn.clicked.connect(self.close)
        layout.addWidget(close_btn, alignment=Qt.AlignmentFlag.AlignRight)
