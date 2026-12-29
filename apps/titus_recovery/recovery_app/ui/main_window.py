"""Master MainWindow for Titus Recovery Software with Title Bar, Menu Bar, Toolbar, Search Bar, Scrollbars, Status Bar, and AI Chatbot."""

from __future__ import annotations

import os
import threading
import time
from typing import List, Optional

from PyQt6.QtCore import Qt, QThread, QUrl, pyqtSignal
from PyQt6.QtGui import QAction, QColor, QDesktopServices, QKeySequence
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenuBar,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSplitter,
    QStatusBar,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QToolBar,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..core.chatbot_service import RecoveryContext
from ..core.drive_discovery import discover_drives, is_admin, relaunch_as_admin
from ..core.models import (
    FILE_CATEGORIES,
    DriveInfo,
    FoundFile,
    ScanMedia,
    ScanStats,
    SearchQuery,
    ValidationStatus,
    filter_and_sort_files,
    format_bytes,
    is_same_volume,
    resolve_recycle_bin_names,
)
from ..core.python_carver import create_demo_disk_image
from ..core.reclaim_bridge import (
    RecoveryEngine,
    export_scan_report_csv,
    export_scan_report_json,
)
from .advanced_dialogs import DiskImagerDialog, PartitionProbeDialog, VirtualRaidDialog
from .assets import get_app_icon
from .chatbot_panel import ChatbotPanel
from .hex_preview_widget import HexPreviewWidget
from .search_bar import SearchFilterBar
from .theme import DARK_STYLESHEET, LIGHT_STYLESHEET
from .title_bar import TitusTitleBar


class ScanWorker(QThread):
    progress = pyqtSignal(int, int, float)  # bytes_scanned, total_bytes, elapsed
    item_found = pyqtSignal(object)  # FoundFile
    status_note = pyqtSignal(str)
    finished_scan = pyqtSignal(list, object, str, bool)  # items, stats, error, permission_denied

    def __init__(
        self,
        engine: RecoveryEngine,
        source_path: str,
        media: ScanMedia,
        unused_only: bool,
        metadata_only: bool = False,
        total_bytes_hint: int = 0,
        parent=None,
    ):
        super().__init__(parent)
        self.engine = engine
        self.source_path = source_path
        self.media = media
        self.unused_only = unused_only
        self.metadata_only = metadata_only
        self.total_bytes_hint = total_bytes_hint
        self.cancel_event = threading.Event()
        self._start = time.monotonic()

    def stop(self) -> None:
        self.cancel_event.set()

    def run(self) -> None:
        try:
            items, stats = self.engine.scan(
                source_path=self.source_path,
                media=self.media,
                unused_only=self.unused_only,
                metadata_only=self.metadata_only,
                total_bytes_hint=self.total_bytes_hint,
                cancel_event=self.cancel_event,
                progress_cb=lambda cur, tot: self.progress.emit(
                    cur, tot, max(0.01, time.monotonic() - self._start)
                ),
                found_cb=lambda item: self.item_found.emit(item),
                status_cb=lambda msg: self.status_note.emit(msg),
            )
            self.finished_scan.emit(items, stats, "", False)
        except PermissionError as exc:
            self.finished_scan.emit(
                [],
                ScanStats(engine_name=self.engine.active_backend_name),
                str(exc),
                True,
            )
        except Exception as exc:
            low = str(exc).lower()
            is_perm = (
                "permission denied" in low
                or "access is denied" in low
                or "os error 5" in low
                or "administrator" in low
            )
            self.finished_scan.emit(
                [],
                ScanStats(engine_name=self.engine.active_backend_name),
                str(exc),
                is_perm,
            )


class RecoverWorker(QThread):
    progress = pyqtSignal(int, int, str)
    finished_recover = pyqtSignal(list, list)

    def __init__(
        self,
        engine: RecoveryEngine,
        source_path: str,
        dest_dir: str,
        items: List[FoundFile],
        group_by_type: bool = False,
        preserve_folders: bool = False,
        parent=None,
    ):
        super().__init__(parent)
        self.engine = engine
        self.source_path = source_path
        self.dest_dir = dest_dir
        self.items = items
        self.group_by_type = group_by_type
        self.preserve_folders = preserve_folders

    def run(self) -> None:
        recovered, failures = self.engine.recover_items(
            source_path=self.source_path,
            dest_dir=self.dest_dir,
            items=self.items,
            progress_cb=lambda cur, tot, msg: self.progress.emit(cur, tot, msg),
            group_by_type=self.group_by_type,
            preserve_folders=self.preserve_folders,
        )
        self.finished_recover.emit(recovered, failures)


class TitusRecoveryMainWindow(QMainWindow):
    """Titus Recovery Software main desktop window powered by sudo-py-dev/reclaim."""

    def __init__(self, use_frameless_titlebar: bool = True):
        super().__init__()
        self.setObjectName("MainShell")
        self.setWindowTitle("Titus Recovery Software")
        self.setWindowIcon(get_app_icon())
        self.resize(1380, 860)
        self.setMinimumSize(1020, 680)
        if use_frameless_titlebar:
            self.setWindowFlags(self.windowFlags() | Qt.WindowType.FramelessWindowHint)

        self._dark_mode = True
        self.setStyleSheet(DARK_STYLESHEET)

        # Core state
        self.engine = RecoveryEngine()
        self.drives: List[DriveInfo] = []
        self.custom_images: List[DriveInfo] = []
        self.source_path: str = ""
        self._selected_drive_size: int = 0
        self.dest_dir: str = ""
        self.all_found: List[FoundFile] = []
        self.filtered_found: List[FoundFile] = []
        self.last_stats: Optional[ScanStats] = None
        self._scan_worker: Optional[ScanWorker] = None
        self._recover_worker: Optional[RecoverWorker] = None
        self._updating_table = False

        self._build_top_bars()
        self._build_central_workspace()
        self._build_status_bar()
        self.refresh_drives()

    # ------------------------------------------------------------------
    # Top Bars: Title Bar + Menu Bar + Toolbar
    # ------------------------------------------------------------------
    def _build_top_bars(self) -> None:
        # 1. Title Bar + Menu Bar container placed in QMainWindow's menuWidget slot
        top_container = QWidget()
        top_layout = QVBoxLayout(top_container)
        top_layout.setContentsMargins(0, 0, 0, 0)
        top_layout.setSpacing(0)

        self.title_bar = TitusTitleBar(self)
        self.title_bar.set_engine_label(self.engine.active_backend_name)
        self.title_bar.set_admin_state(is_admin())
        self.title_bar.admin_relaunch_requested.connect(self.relaunch_elevated)
        self.title_bar.toggle_theme_requested.connect(self.toggle_theme)
        self.title_bar.toggle_chatbot_requested.connect(self.toggle_chatbot_panel)
        self.title_bar.help_requested.connect(self.show_about_dialog)
        self.title_bar.minimize_requested.connect(self.showMinimized)
        self.title_bar.maximize_restore_requested.connect(self._toggle_maximize_restore)
        self.title_bar.close_requested.connect(self.close)
        top_layout.addWidget(self.title_bar)

        self.menu_bar = QMenuBar(self)
        self._populate_menu_bar(self.menu_bar)
        top_layout.addWidget(self.menu_bar)
        self.setMenuWidget(top_container)

        # 2. Toolbar
        self.toolbar = QToolBar("Main Toolbar", self)
        self.toolbar.setObjectName("MainToolBar")
        self.toolbar.setMovable(False)
        self.toolbar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
        self._populate_toolbar(self.toolbar)
        self.addToolBar(Qt.ToolBarArea.TopToolBarArea, self.toolbar)

    def _populate_menu_bar(self, mb: QMenuBar) -> None:
        # File Menu
        file_menu = mb.addMenu("&File")
        self.act_open_image = QAction("Open Disk Image (.img/.dd/.raw)...", self)
        self.act_open_image.setShortcut(QKeySequence("Ctrl+O"))
        self.act_open_image.triggered.connect(self.open_disk_image_dialog)
        file_menu.addAction(self.act_open_image)

        self.act_set_dest = QAction("Select Recovery Destination Folder...", self)
        self.act_set_dest.setShortcut(QKeySequence("Ctrl+D"))
        self.act_set_dest.triggered.connect(self.select_destination_dialog)
        file_menu.addAction(self.act_set_dest)

        self.act_demo_img = QAction("Create Demo Disk Image...", self)
        self.act_demo_img.triggered.connect(self.create_demo_image_workflow)
        file_menu.addAction(self.act_demo_img)

        file_menu.addSeparator()
        act_export_json = QAction("Export Scan Report (JSON)...", self)
        act_export_json.triggered.connect(lambda: self.export_report("json"))
        file_menu.addAction(act_export_json)

        act_export_csv = QAction("Export Scan Report (CSV)...", self)
        act_export_csv.triggered.connect(lambda: self.export_report("csv"))
        file_menu.addAction(act_export_csv)

        file_menu.addSeparator()
        act_exit = QAction("E&xit", self)
        act_exit.setShortcut(QKeySequence("Ctrl+Q"))
        act_exit.triggered.connect(self.close)
        file_menu.addAction(act_exit)

        # Scan Menu
        scan_menu = mb.addMenu("&Scan")
        self.act_start_scan = QAction("Start Deep Scan", self)
        self.act_start_scan.setShortcut(QKeySequence("F9"))
        self.act_start_scan.triggered.connect(self.start_scan)
        scan_menu.addAction(self.act_start_scan)

        self.act_stop_scan = QAction("Stop Scan", self)
        self.act_stop_scan.setShortcut(QKeySequence("Esc"))
        self.act_stop_scan.setEnabled(False)
        self.act_stop_scan.triggered.connect(self.stop_scan)
        scan_menu.addAction(self.act_stop_scan)

        scan_menu.addSeparator()
        self.act_refresh_drives = QAction("Refresh Drives", self)
        self.act_refresh_drives.setShortcut(QKeySequence("F5"))
        self.act_refresh_drives.triggered.connect(self.refresh_drives)
        scan_menu.addAction(self.act_refresh_drives)

        act_find = QAction("Focus Search Bar", self)
        act_find.setShortcut(QKeySequence("Ctrl+F"))
        act_find.triggered.connect(lambda: self.search_bar.focus_search())
        scan_menu.addAction(act_find)

        scan_menu.addSeparator()
        act_sel_val = QAction("Select All Validated Files", self)
        act_sel_val.triggered.connect(self.select_all_validated)
        scan_menu.addAction(act_sel_val)

        act_sel_none = QAction("Clear Selection", self)
        act_sel_none.triggered.connect(self.clear_selection)
        scan_menu.addAction(act_sel_none)

        # Recover Menu
        recover_menu = mb.addMenu("&Recover")
        self.act_recover = QAction("Recover Selected Files...", self)
        self.act_recover.setShortcut(QKeySequence("Ctrl+R"))
        self.act_recover.triggered.connect(self.recover_selected)
        recover_menu.addAction(self.act_recover)

        act_open_dest = QAction("Open Destination Folder", self)
        act_open_dest.triggered.connect(self.open_destination_folder)
        recover_menu.addAction(act_open_dest)

        # View Menu
        view_menu = mb.addMenu("&View")
        self.act_toggle_drives = QAction("Show Drives Sidebar", self, checkable=True, checked=True)
        self.act_toggle_drives.triggered.connect(lambda checked: self.drives_panel.setVisible(checked))
        view_menu.addAction(self.act_toggle_drives)

        self.act_toggle_inspector = QAction("Show Preview & Hex Inspector", self, checkable=True, checked=True)
        self.act_toggle_inspector.triggered.connect(lambda checked: self.inspector.setVisible(checked))
        view_menu.addAction(self.act_toggle_inspector)

        self.act_toggle_chatbot = QAction("Show AI Recovery Chatbot", self, checkable=True, checked=True)
        self.act_toggle_chatbot.setShortcut(QKeySequence("Ctrl+B"))
        self.act_toggle_chatbot.triggered.connect(self.toggle_chatbot_panel)
        view_menu.addAction(self.act_toggle_chatbot)

        view_menu.addSeparator()
        act_theme = QAction("Toggle Dark / Light Theme", self)
        act_theme.triggered.connect(self.toggle_theme)
        view_menu.addAction(act_theme)

        # Tools Menu
        tools_menu = mb.addMenu("&Tools")
        act_hex = QAction("Open Hex Sector Viewer", self)
        act_hex.triggered.connect(self._focus_hex_inspector)
        tools_menu.addAction(act_hex)

        act_probe = QAction("Partition & Backup Header Probe...", self)
        act_probe.triggered.connect(self.open_partition_probe_dialog)
        tools_menu.addAction(act_probe)

        act_imager = QAction("Non-Destructive Disk Imager (Sector Clone)...", self)
        act_imager.triggered.connect(self.open_disk_imager_dialog)
        tools_menu.addAction(act_imager)

        act_raid = QAction("Virtual RAID Assembly (RAID-0/1/5/JBOD)...", self)
        act_raid.triggered.connect(self.open_virtual_raid_dialog)
        tools_menu.addAction(act_raid)

        tools_menu.addSeparator()
        act_diag = QAction("Engine Diagnostics (Reclaim Rust / Python)", self)
        act_diag.triggered.connect(self.show_engine_diagnostics)
        tools_menu.addAction(act_diag)

        act_admin = QAction("Restart as Administrator (Raw Drive Access)", self)
        act_admin.triggered.connect(self.relaunch_elevated)
        tools_menu.addAction(act_admin)

        # Help Menu
        help_menu = mb.addMenu("&Help")
        act_trim = QAction("SSD TRIM & Recovery Safety Guide", self)
        act_trim.triggered.connect(lambda: self.chatbot_panel.send_message("Explain SSD TRIM and safe recovery steps"))
        help_menu.addAction(act_trim)

        act_about = QAction("About Titus Recovery Software", self)
        act_about.triggered.connect(self.show_about_dialog)
        help_menu.addAction(act_about)

    def _populate_toolbar(self, tb: QToolBar) -> None:
        self.tb_refresh_btn = QPushButton("↻ Refresh Drives")
        self.tb_refresh_btn.clicked.connect(self.refresh_drives)
        tb.addWidget(self.tb_refresh_btn)

        self.tb_open_img_btn = QPushButton("Open Image...")
        self.tb_open_img_btn.clicked.connect(self.open_disk_image_dialog)
        tb.addWidget(self.tb_open_img_btn)

        self.tb_demo_btn = QPushButton("Demo Image")
        self.tb_demo_btn.setToolTip("Generate & mount a safe sample .img file to test carving immediately")
        self.tb_demo_btn.clicked.connect(self.create_demo_image_workflow)
        tb.addWidget(self.tb_demo_btn)

        tb.addSeparator()

        tb.addWidget(QLabel(" Media: "))
        self.tb_media_combo = QComboBox()
        for cat in FILE_CATEGORIES:
            self.tb_media_combo.addItem(cat)
        tb.addWidget(self.tb_media_combo)

        tb.addWidget(QLabel(" Mode: "))
        self.tb_mode_combo = QComboBox()
        self.tb_mode_combo.addItem("Quick Scan: Exact Deleted Files (NTFS/FAT)", (True, True))
        self.tb_mode_combo.addItem("Deleted Files + Free Space (FS Map)", (True, False))
        self.tb_mode_combo.addItem("Deep Signature Scan (All Sectors)", (False, False))
        self.tb_mode_combo.setToolTip(
            "Quick Scan reads NTFS MFT / FAT / ext4 metadata to recover exact deleted filenames & folder trees in seconds. "
            "Deleted Files + Free Space also carves unallocated clusters. "
            "Deep Signature Scan carves every sector (best for formatted/raw disk images)."
        )
        tb.addWidget(self.tb_mode_combo)

        tb.addSeparator()

        self.tb_scan_btn = QPushButton("▶ Start Scan")
        self.tb_scan_btn.setObjectName("PrimaryBtn")
        self.tb_scan_btn.clicked.connect(self.start_scan)
        tb.addWidget(self.tb_scan_btn)

        self.tb_stop_btn = QPushButton("■ Stop")
        self.tb_stop_btn.setObjectName("DangerBtn")
        self.tb_stop_btn.setEnabled(False)
        self.tb_stop_btn.clicked.connect(self.stop_scan)
        tb.addWidget(self.tb_stop_btn)

        self.tb_recover_btn = QPushButton("⬇ Recover Selected")
        self.tb_recover_btn.setObjectName("SuccessBtn")
        self.tb_recover_btn.clicked.connect(self.recover_selected)
        tb.addWidget(self.tb_recover_btn)

        tb.addSeparator()

        self.tb_hex_btn = QPushButton("Hex View")
        self.tb_hex_btn.clicked.connect(self._focus_hex_inspector)
        tb.addWidget(self.tb_hex_btn)

        self.tb_chat_btn = QPushButton("AI Chatbot")
        self.tb_chat_btn.setCheckable(True)
        self.tb_chat_btn.setChecked(True)
        self.tb_chat_btn.clicked.connect(self.toggle_chatbot_panel)
        tb.addWidget(self.tb_chat_btn)

    # ------------------------------------------------------------------
    # Central Workspace: Search Bar + 3-Pane Splitter with Scrollbars
    # ------------------------------------------------------------------
    def _build_central_workspace(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        outer = QVBoxLayout(central)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # 3. Search Bar
        self.search_bar = SearchFilterBar(self)
        self.search_bar.query_changed.connect(self.apply_filters)
        outer.addWidget(self.search_bar)

        # Main 3-Pane Splitter
        workspace_pad = QWidget()
        pad_layout = QVBoxLayout(workspace_pad)
        pad_layout.setContentsMargins(8, 8, 8, 8)
        pad_layout.setSpacing(8)

        self.main_splitter = QSplitter(Qt.Orientation.Horizontal)

        # Left Panel: Drives & Disk Images (inside QScrollArea + QListWidget with scrollbars)
        self.drives_panel = self._build_drives_sidebar()
        self.main_splitter.addWidget(self.drives_panel)

        # Center Panel: Recovered Files Table + Bottom Inspector Splitter
        center_splitter = QSplitter(Qt.Orientation.Vertical)
        self.results_panel = self._build_results_panel()
        center_splitter.addWidget(self.results_panel)

        self.inspector = HexPreviewWidget(self, inspect_fn=self.engine.inspect_bytes)
        center_splitter.addWidget(self.inspector)
        center_splitter.setStretchFactor(0, 3)
        center_splitter.setStretchFactor(1, 2)
        self.main_splitter.addWidget(center_splitter)

        # Right Panel: Titus Recovery Assistant Chatbot
        self.chatbot_panel = ChatbotPanel(context_provider=self._build_chatbot_context, parent=self)
        self.chatbot_panel.ui_action_triggered.connect(self._handle_chatbot_action)
        self.chatbot_panel.provider_status_changed.connect(self._update_ai_status_label)
        self.main_splitter.addWidget(self.chatbot_panel)

        self.main_splitter.setStretchFactor(0, 1)
        self.main_splitter.setStretchFactor(1, 3)
        self.main_splitter.setStretchFactor(2, 1)
        self.main_splitter.setSizes([255, 760, 330])

        pad_layout.addWidget(self.main_splitter, 1)
        outer.addWidget(workspace_pad, 1)

    def _build_drives_sidebar(self) -> QFrame:
        panel = QFrame()
        panel.setObjectName("SidePanel")
        panel.setMinimumWidth(220)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)

        header = QHBoxLayout()
        lbl = QLabel("DRIVES & DISK IMAGES")
        lbl.setObjectName("SectionHeader")
        header.addWidget(lbl)
        header.addStretch(1)
        ref_btn = QPushButton("↻")
        ref_btn.setFixedWidth(28)
        ref_btn.setToolTip("Refresh detected drives")
        ref_btn.clicked.connect(self.refresh_drives)
        header.addWidget(ref_btn)
        layout.addLayout(header)

        # Scrollable list of drives/images with vertical & horizontal scrollbars
        self.drive_list = QListWidget()
        self.drive_list.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.drive_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.drive_list.currentRowChanged.connect(self._on_drive_selected)
        layout.addWidget(self.drive_list, 1)

        # Drive / Destination quick controls inside a scrollable info box
        info_scroll = QScrollArea()
        info_scroll.setWidgetResizable(True)
        info_scroll.setFixedHeight(182)
        info_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        info_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)

        info_inner = QWidget()
        info_layout = QVBoxLayout(info_inner)
        info_layout.setContentsMargins(6, 6, 6, 8)
        info_layout.setSpacing(6)

        self.drive_info_lbl = QLabel("Select a drive or open a disk image (.img/.dd/.raw).")
        self.drive_info_lbl.setWordWrap(True)
        self.drive_info_lbl.setStyleSheet("font-size: 11px; color: #94a3b8;")
        info_layout.addWidget(self.drive_info_lbl)

        self.dest_lbl = QLabel("Destination: Not set")
        self.dest_lbl.setWordWrap(True)
        self.dest_lbl.setStyleSheet("font-size: 11px;")
        info_layout.addWidget(self.dest_lbl)

        pick_dest_btn = QPushButton("Choose Destination Folder...")
        pick_dest_btn.clicked.connect(self.select_destination_dialog)
        info_layout.addWidget(pick_dest_btn)

        info_scroll.setWidget(info_inner)
        layout.addWidget(info_scroll)
        return panel

    def _build_results_panel(self) -> QFrame:
        panel = QFrame()
        panel.setObjectName("CenterPanel")
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(6)

        top_row = QHBoxLayout()
        lbl = QLabel("RECOVERABLE FILES")
        lbl.setObjectName("SectionHeader")
        top_row.addWidget(lbl)

        self.select_all_chk = QCheckBox("Select Visible")
        self.select_all_chk.stateChanged.connect(self._toggle_select_visible)
        top_row.addWidget(self.select_all_chk)

        btn_sel_val = QPushButton("Select Validated")
        btn_sel_val.setStyleSheet("padding: 3px 9px; font-size: 11px;")
        btn_sel_val.clicked.connect(self.select_all_validated)
        top_row.addWidget(btn_sel_val)

        self.preserve_folders_chk = QCheckBox("Preserve Original Folders")
        self.preserve_folders_chk.setChecked(True)
        self.preserve_folders_chk.setToolTip(
            "Recreate original NTFS directory paths when recovering so deleted programs stay together with their DLLs and data files"
        )
        top_row.addWidget(self.preserve_folders_chk)

        self.group_by_type_chk = QCheckBox("Group by Type")
        self.group_by_type_chk.setToolTip("Organize carved/root files into Filesystem_Metadata and Orphaned_Carved/<ext> subfolders")
        top_row.addWidget(self.group_by_type_chk)

        top_row.addStretch(1)
        self.selection_summary_lbl = QLabel("0 selected (0 B)")
        self.selection_summary_lbl.setObjectName("BadgeCount")
        top_row.addWidget(self.selection_summary_lbl)
        layout.addLayout(top_row)

        self.results_tabs = QTabWidget()

        self.results_table = QTableWidget(0, 7)
        self.results_table.setHorizontalHeaderLabels([
            "Sel",
            "Name",
            "Type",
            "Layer",
            "Category",
            "Size",
            "Health, Folder & Offset",
        ])
        self.results_table.setAlternatingRowColors(True)
        self.results_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.results_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.results_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.results_table.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
        self.results_table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.results_table.verticalHeader().setVisible(False)

        header = self.results_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(6, QHeaderView.ResizeMode.Stretch)

        self.results_table.itemSelectionChanged.connect(self._on_result_row_selected)
        self.results_table.itemChanged.connect(self._on_table_item_changed)
        self.results_tabs.addTab(self.results_table, "Files Table")

        self.results_tree = QTreeWidget()
        self.results_tree.setHeaderLabels(["Folder / File", "Size", "Health / Validation", "Offset"])
        self.results_tree.setAlternatingRowColors(True)
        self.results_tree.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
        self.results_tree.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.results_tree.itemSelectionChanged.connect(self._on_tree_item_selected)
        self.results_tree.itemDoubleClicked.connect(self._select_tree_folder_files)
        self.results_tabs.addTab(self.results_tree, "Folder Tree (Double-Click Folder to Select App)")

        layout.addWidget(self.results_tabs, 1)
        return panel

    # ------------------------------------------------------------------
    # Status Bar
    # ------------------------------------------------------------------
    def _build_status_bar(self) -> None:
        sb = QStatusBar(self)
        self.setStatusBar(sb)

        self.status_msg_lbl = QLabel(f"Ready • {self.engine.active_backend_name}")
        sb.addWidget(self.status_msg_lbl, 2)

        self.progress_bar = QProgressBar()
        self.progress_bar.setFixedWidth(180)
        self.progress_bar.setValue(0)
        self.progress_bar.setFormat("%p%")
        sb.addPermanentWidget(self.progress_bar)

        self.throughput_lbl = QLabel("0 B scanned")
        sb.addPermanentWidget(self.throughput_lbl)

        self.dest_safety_lbl = QLabel("Dest: Not set")
        sb.addPermanentWidget(self.dest_safety_lbl)

        self.ai_status_lbl = QLabel(f"AI: {self.chatbot_panel.provider_label()}")
        sb.addPermanentWidget(self.ai_status_lbl)

    # ------------------------------------------------------------------
    # Drives & Images
    # ------------------------------------------------------------------
    def refresh_drives(self) -> None:
        self.drives = discover_drives()
        self._rebuild_drive_list()
        self.status_msg_lbl.setText(
            f"Discovered {len(self.drives)} system drive(s) • {self.engine.active_backend_name}"
        )

    def _rebuild_drive_list(self) -> None:
        self.drive_list.clear()
        combined = list(self.custom_images) + list(self.drives)
        for drv in combined:
            prefix = "[IMG]" if drv.is_image else ("[SYS]" if drv.system else "[DRV]")
            lock_tag = " [Encrypted]" if drv.encrypted else (" [Phone]" if drv.phone else "")
            item = QListWidgetItem(f"{prefix} {drv.display_title}{lock_tag}")
            item.setData(Qt.ItemDataRole.UserRole, drv)
            self.drive_list.addItem(item)
        if combined and self.drive_list.currentRow() < 0:
            self.drive_list.setCurrentRow(0)

    def _on_drive_selected(self, row: int) -> None:
        if row < 0:
            return
        item = self.drive_list.item(row)
        if item is None:
            return
        drv: DriveInfo = item.data(Qt.ItemDataRole.UserRole)
        self.source_path = drv.path
        self._selected_drive_size = drv.size
        self.title_bar.set_source_label(os.path.basename(drv.path) or drv.path)
        warn = "⚠️ System volume: read-only scan; save elsewhere." if drv.system else ""
        if not drv.scannable:
            warn = "⚠️ Locked / unsupported source (encrypted or MTP device)."
        self.drive_info_lbl.setText(
            f"Path: {drv.path}\nType: {drv.kind}\nSize: {format_bytes(drv.size)}\nLocation: {drv.location}\n{warn}".strip()
        )
        # Prefer Quick Scan (exact MFT/FAT metadata) on mounted drives, Deep Signature Scan on raw .img files
        if drv.is_image:
            self.tb_mode_combo.setCurrentIndex(2)
        else:
            self.tb_mode_combo.setCurrentIndex(0)
        self._refresh_destination_safety()

    def open_disk_image_dialog(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Open Raw Disk Image",
            os.path.expanduser("~"),
            "Disk Images (*.img *.dd *.raw *.iso *.bin);;All Files (*)",
        )
        if path:
            self.mount_image_path(path)

    def mount_image_path(self, path: str) -> None:
        size = os.path.getsize(path) if os.path.isfile(path) else 0
        img_drive = DriveInfo(
            path=path,
            name=os.path.basename(path),
            size=size,
            kind="Disk Image",
            location=os.path.dirname(path),
            mounted=False,
            is_image=True,
        )
        self.custom_images = [d for d in self.custom_images if d.path != path]
        self.custom_images.insert(0, img_drive)
        self._rebuild_drive_list()
        self.drive_list.setCurrentRow(0)
        self.status_msg_lbl.setText(f"Loaded disk image: {img_drive.name} ({format_bytes(size)})")

    def create_demo_image_workflow(self) -> None:
        default_dir = os.path.join(os.path.expanduser("~"), ".titus_recovery_demo")
        os.makedirs(default_dir, exist_ok=True)
        out_path = os.path.join(default_dir, "titus_demo_disk.img")
        create_demo_disk_image(out_path)
        self.mount_image_path(out_path)
        self.status_msg_lbl.setText(f"Created & loaded demo image: {out_path}")

    def select_destination_dialog(self) -> None:
        folder = QFileDialog.getExistingDirectory(
            self,
            "Select Recovery Destination Folder (Different Drive Recommended)",
            self.dest_dir or os.path.expanduser("~"),
        )
        if folder:
            self.dest_dir = folder
            self.dest_lbl.setText(f"Destination: {folder}")
            self._refresh_destination_safety()

    def _refresh_destination_safety(self) -> None:
        if not self.dest_dir:
            self.dest_safety_lbl.setText("Dest: Not set")
            self.dest_safety_lbl.setStyleSheet("")
            return
        if self.source_path and is_same_volume(self.source_path, self.dest_dir):
            self.dest_safety_lbl.setText("⚠️ Dest: Same Volume!")
            self.dest_safety_lbl.setStyleSheet("color: #f87171; font-weight: 700;")
        else:
            self.dest_safety_lbl.setText("✓ Dest: Safe Volume")
            self.dest_safety_lbl.setStyleSheet("color: #34d399; font-weight: 700;")

    def open_destination_folder(self) -> None:
        if self.dest_dir and os.path.isdir(self.dest_dir):
            QDesktopServices.openUrl(QUrl.fromLocalFile(self.dest_dir))
        else:
            QMessageBox.information(self, "Destination Folder", "No valid destination folder is selected yet.")

    # ------------------------------------------------------------------
    # Scanning & Filtering
    # ------------------------------------------------------------------
    def start_scan(self) -> None:
        if self._scan_worker is not None and self._scan_worker.isRunning():
            return
        if not self.source_path:
            QMessageBox.warning(self, "No Source Selected", "Select a drive or open a disk image (.img/.dd) first.")
            return

        media = ScanMedia.from_category_index(self.tb_media_combo.currentIndex())
        mode_data = self.tb_mode_combo.currentData()
        if isinstance(mode_data, tuple) and len(mode_data) == 2:
            unused_only, metadata_only = bool(mode_data[0]), bool(mode_data[1])
        else:
            unused_only, metadata_only = bool(mode_data), False

        self.all_found.clear()
        self.filtered_found.clear()
        self.results_table.setRowCount(0)
        self.results_tree.clear()
        self.inspector.clear()
        self.progress_bar.setValue(0)
        self._set_scanning_ui(True)

        self._scan_worker = ScanWorker(
            engine=self.engine,
            source_path=self.source_path,
            media=media,
            unused_only=unused_only,
            metadata_only=metadata_only,
            total_bytes_hint=self._selected_drive_size,
            parent=self,
        )
        self._scan_worker.progress.connect(self._on_scan_progress)
        self._scan_worker.item_found.connect(self._on_item_found)
        self._scan_worker.status_note.connect(lambda msg: self.status_msg_lbl.setText(msg))
        self._scan_worker.finished_scan.connect(self._on_scan_finished)
        self._scan_worker.start()

    def stop_scan(self) -> None:
        if self._scan_worker is not None and self._scan_worker.isRunning():
            self._scan_worker.stop()
            self.status_msg_lbl.setText("Stopping scan...")

    def _set_scanning_ui(self, running: bool) -> None:
        self.tb_scan_btn.setEnabled(not running)
        self.act_start_scan.setEnabled(not running)
        self.tb_stop_btn.setEnabled(running)
        self.act_stop_scan.setEnabled(running)

    def _on_scan_progress(self, bytes_scanned: int, total_bytes: int, elapsed: float) -> None:
        if total_bytes > 0:
            pct = min(100, int((bytes_scanned * 100) / total_bytes))
            self.progress_bar.setValue(pct)
        mbps = (bytes_scanned / (1024 * 1024)) / max(0.01, elapsed)
        self.throughput_lbl.setText(f"{format_bytes(bytes_scanned)} ({mbps:.1f} MiB/s)")

    def _on_item_found(self, item: FoundFile) -> None:
        self.all_found.append(item)
        if self.search_bar.current_query().matches(item):
            self.filtered_found.append(item)
            self._append_table_row(item)
        self.search_bar.update_match_counts(len(self.filtered_found), len(self.all_found))
        self._update_selection_summary()

    def _on_scan_finished(
        self,
        items: List[FoundFile],
        stats: ScanStats,
        error: str,
        permission_denied: bool = False,
    ) -> None:
        self._set_scanning_ui(False)
        self.last_stats = stats
        if error:
            if permission_denied:
                self.status_msg_lbl.setText("Permission denied opening drive — Administrator privileges required")
                if os.name == "nt" and not is_admin():
                    ans = QMessageBox.warning(
                        self,
                        "Administrator Privileges Required",
                        f"Windows denied read access to {self.source_path}.\n\n"
                        "Raw drive scanning requires Administrator (UAC) privileges.\n"
                        "Restart Titus Recovery Software as Administrator now?",
                        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                        QMessageBox.StandardButton.Yes,
                    )
                    if ans == QMessageBox.StandardButton.Yes:
                        self.relaunch_elevated()
                    return
                QMessageBox.warning(
                    self,
                    "Permission Denied",
                    f"Access denied opening {self.source_path}.\n\n"
                    f"Details: {error}",
                )
                return

            self.status_msg_lbl.setText(f"Scan error: {error}")
            QMessageBox.critical(self, "Scan Error", error)
            return

        if items and not self.all_found:
            self.all_found = items

        self.all_found = resolve_recycle_bin_names(self.all_found)

        if stats.cancelled:
            pct = stats.progress_percent
        elif stats.total_bytes > 0 and stats.bytes_scanned > 0:
            pct = min(100, int((stats.bytes_scanned * 100) / stats.total_bytes))
            if pct >= 99:
                pct = 100
        else:
            pct = 100
        self.progress_bar.setValue(pct)
        self.apply_filters(self.search_bar.current_query())
        state_word = "Stopped" if stats.cancelled else ("Partial Scan" if pct < 100 else "Completed")
        fs_note = f" [{stats.filesystem}]" if stats.filesystem else ""
        health_parts = []
        if stats.intact_count + stats.resident_count > 0:
            health_parts.append(f"{stats.intact_count + stats.resident_count} intact")
        if stats.trimmed_count > 0:
            health_parts.append(f"{stats.trimmed_count} TRIM-wiped")
        if stats.overwritten_count > 0:
            health_parts.append(f"{stats.overwritten_count} overwritten")
        health_note = f" ({', '.join(health_parts)})" if health_parts else ""
        if self.all_found and not self.filtered_found:
            self.status_msg_lbl.setText(
                f"{state_word}{fs_note} • {len(self.all_found)} found{health_note} — all hidden by DLL/TRIM filters (click Reset to view)"
            )
        else:
            self.status_msg_lbl.setText(
                f"{state_word}{fs_note} • Shown {len(self.filtered_found)} / {len(self.all_found)}{health_note} in {stats.elapsed_seconds:.2f}s"
            )

    def apply_filters(self, query: Optional[SearchQuery] = None) -> None:
        q = query or self.search_bar.current_query()
        self.filtered_found = filter_and_sort_files(self.all_found, q)
        self._populate_table(self.filtered_found)
        self.search_bar.update_match_counts(len(self.filtered_found), len(self.all_found))
        self._update_selection_summary()

    def _populate_table(self, items: List[FoundFile]) -> None:
        self._updating_table = True
        self.results_table.setRowCount(0)
        for item in items:
            self._append_table_row(item)
        self._updating_table = False
        self._populate_tree(items)

    def _populate_tree(self, items: List[FoundFile]) -> None:
        self.results_tree.clear()
        fs_root = QTreeWidgetItem(["Filesystem Metadata (Original Folders)", "", "", ""])
        carved_root = QTreeWidgetItem(["Orphaned Carved (by Extension)", "", "", ""])
        folder_nodes: dict[tuple[str, ...], QTreeWidgetItem] = {}
        fs_cat_buckets: dict[str, QTreeWidgetItem] = {}
        carved_buckets: dict[str, QTreeWidgetItem] = {}

        for item in items:
            leaf = QTreeWidgetItem([
                item.display_name,
                format_bytes(item.size),
                item.integrity_label,
                item.offset_hex,
            ])
            leaf.setData(0, Qt.ItemDataRole.UserRole, item)
            if item.recovery_layer == "FS Metadata":
                if item.folder_path:
                    parts = [
                        p
                        for p in item.folder_path.replace("/", "\\").split("\\")
                        if p and p not in (".", "..")
                    ]
                else:
                    parts = []
                if parts:
                    parent_node = fs_root
                    prefix: list[str] = []
                    for seg in parts:
                        prefix.append(seg)
                        key = tuple(prefix)
                        if key not in folder_nodes:
                            node = QTreeWidgetItem([seg, "", "Folder", ""])
                            folder_nodes[key] = node
                            parent_node.addChild(node)
                        parent_node = folder_nodes[key]
                    parent_node.addChild(leaf)
                else:
                    cat = item.category
                    if cat not in fs_cat_buckets:
                        bucket = QTreeWidgetItem([cat, "", "Category", ""])
                        fs_cat_buckets[cat] = bucket
                        fs_root.addChild(bucket)
                    fs_cat_buckets[cat].addChild(leaf)
            else:
                ext = f".{item.kind.lower()}"
                if ext not in carved_buckets:
                    bucket = QTreeWidgetItem([ext, "", "", ""])
                    carved_buckets[ext] = bucket
                    carved_root.addChild(bucket)
                carved_buckets[ext].addChild(leaf)

        if fs_root.childCount() > 0:
            fs_count = sum(1 for it in items if it.recovery_layer == "FS Metadata")
            fs_root.setText(1, f"{fs_count} files")
            self.results_tree.addTopLevelItem(fs_root)
            fs_root.setExpanded(True)
        if carved_root.childCount() > 0:
            carved_root.setText(1, f"{sum(b.childCount() for b in carved_buckets.values())} files")
            self.results_tree.addTopLevelItem(carved_root)
            carved_root.setExpanded(True)

    def _append_table_row(self, item: FoundFile) -> None:
        was_updating = self._updating_table
        self._updating_table = True
        row = self.results_table.rowCount()
        self.results_table.insertRow(row)

        chk_item = QTableWidgetItem()
        chk_item.setFlags(Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
        chk_item.setCheckState(Qt.CheckState.Checked if item.selected else Qt.CheckState.Unchecked)
        chk_item.setData(Qt.ItemDataRole.UserRole, item)

        name_item = QTableWidgetItem(item.display_name)
        if item.folder_path:
            name_item.setToolTip(f"{item.folder_path}\\{item.display_name}")
        type_item = QTableWidgetItem(item.kind.upper())
        layer_text = item.recovery_layer
        if item.extents and len(item.extents) > 1:
            layer_text = f"{layer_text} ({len(item.extents)} exts)"
        layer_item = QTableWidgetItem(layer_text)
        cat_item = QTableWidgetItem(item.category)
        size_item = QTableWidgetItem(format_bytes(item.size))
        folder_snip = f"{item.folder_path} • " if item.folder_path else ""
        val_item = QTableWidgetItem(f"{item.integrity_label} • {folder_snip}{item.offset_hex}")
        if item.integrity in ("intact", "resident"):
            val_item.setForeground(QColor("#4ade80" if self._dark_mode else "#15803d"))
        elif item.is_damaged:
            val_item.setForeground(QColor("#f87171" if self._dark_mode else "#b91c1c"))

        self.results_table.setItem(row, 0, chk_item)
        self.results_table.setItem(row, 1, name_item)
        self.results_table.setItem(row, 2, type_item)
        self.results_table.setItem(row, 3, layer_item)
        self.results_table.setItem(row, 4, cat_item)
        self.results_table.setItem(row, 5, size_item)
        self.results_table.setItem(row, 6, val_item)
        self._updating_table = was_updating

    def _on_table_item_changed(self, tbl_item: QTableWidgetItem) -> None:
        if self._updating_table or tbl_item.column() != 0:
            return
        found: Optional[FoundFile] = tbl_item.data(Qt.ItemDataRole.UserRole)
        if found is not None:
            found.selected = tbl_item.checkState() == Qt.CheckState.Checked
            self._update_selection_summary()

    def _on_result_row_selected(self) -> None:
        rows = self.results_table.selectionModel().selectedRows()
        if not rows:
            return
        row = rows[0].row()
        chk = self.results_table.item(row, 0)
        if chk is None:
            return
        found: Optional[FoundFile] = chk.data(Qt.ItemDataRole.UserRole)
        if found is not None:
            self.inspector.inspect_item(self.source_path, found)

    def _on_tree_item_selected(self) -> None:
        selected = self.results_tree.selectedItems()
        if not selected:
            return
        found: Optional[FoundFile] = selected[0].data(0, Qt.ItemDataRole.UserRole)
        if found is not None:
            self.inspector.inspect_item(self.source_path, found)

    def _sync_table_checkstates(self) -> None:
        was_updating = self._updating_table
        self._updating_table = True
        for row in range(self.results_table.rowCount()):
            chk = self.results_table.item(row, 0)
            if chk is None:
                continue
            found: Optional[FoundFile] = chk.data(Qt.ItemDataRole.UserRole)
            if found is not None:
                chk.setCheckState(Qt.CheckState.Checked if found.selected else Qt.CheckState.Unchecked)
        self._updating_table = was_updating
        self._update_selection_summary()

    def _select_tree_folder_files(self, tree_item: QTreeWidgetItem, _col: int = 0) -> None:
        found: Optional[FoundFile] = tree_item.data(0, Qt.ItemDataRole.UserRole)
        if found is not None:
            found.selected = not found.selected
            self._sync_table_checkstates()
            return

        collected: List[FoundFile] = []

        def _walk(node: QTreeWidgetItem) -> None:
            it: Optional[FoundFile] = node.data(0, Qt.ItemDataRole.UserRole)
            if it is not None:
                collected.append(it)
            for idx in range(node.childCount()):
                _walk(node.child(idx))

        _walk(tree_item)
        usable = [f for f in collected if not f.is_damaged]
        targets = usable if usable else collected
        for f in targets:
            f.selected = True
        self._sync_table_checkstates()
        if targets:
            self.status_msg_lbl.setText(
                f"Selected {len(targets)} file(s) from folder '{tree_item.text(0)}' for recovery"
            )

    def _toggle_select_visible(self, state: int) -> None:
        checked = state == Qt.CheckState.Checked.value
        for f in self.filtered_found:
            f.selected = checked
        self._populate_table(self.filtered_found)
        self._update_selection_summary()

    def select_all_validated(self) -> None:
        for f in self.all_found:
            f.selected = f.validation != ValidationStatus.UNVERIFIED and not f.is_damaged
        self._populate_table(self.filtered_found)
        self._update_selection_summary()

    def clear_selection(self) -> None:
        for f in self.all_found:
            f.selected = False
        self.select_all_chk.blockSignals(True)
        self.select_all_chk.setChecked(False)
        self.select_all_chk.blockSignals(False)
        self._populate_table(self.filtered_found)
        self._update_selection_summary()

    def _update_selection_summary(self) -> None:
        sel = [f for f in self.all_found if f.selected]
        total_sz = sum(f.size for f in sel)
        self.selection_summary_lbl.setText(f"{len(sel)} selected ({format_bytes(total_sz)})")

    # ------------------------------------------------------------------
    # Recovery & Reports
    # ------------------------------------------------------------------
    def recover_selected(self) -> None:
        selected = [f for f in self.all_found if f.selected]
        if not selected:
            QMessageBox.information(self, "No Files Selected", "Tick one or more files in the results table first.")
            return

        damaged = [f for f in selected if f.is_damaged]
        intact_sel = [f for f in selected if not f.is_damaged]
        if damaged:
            ans = QMessageBox.warning(
                self,
                "TRIM-Wiped / Damaged Files Selected",
                f"{len(damaged)} selected file(s) have SSD TRIM-zeroed or overwritten disk sectors "
                "and will NOT open or run cleanly.\n\n"
                + (
                    f"Skip those {len(damaged)} damaged file(s) and recover only the {len(intact_sel)} intact file(s)?"
                    if intact_sel
                    else "Continue recovering them anyway?"
                ),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.Yes if intact_sel else QMessageBox.StandardButton.No,
            )
            if intact_sel:
                if ans == QMessageBox.StandardButton.Yes:
                    selected = intact_sel
            elif ans != QMessageBox.StandardButton.Yes:
                return

        if not self.dest_dir:
            self.select_destination_dialog()
            if not self.dest_dir:
                return

        if is_same_volume(self.source_path, self.dest_dir):
            ans = QMessageBox.warning(
                self,
                "Same Drive Warning",
                f"The destination folder ({self.dest_dir}) appears to be on the same volume as {self.source_path}.\n\n"
                "Saving recovered files to the scanned drive can overwrite deleted data.\n"
                "Continue anyway?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if ans != QMessageBox.StandardButton.Yes:
                return

        self.progress_bar.setValue(0)
        self._recover_worker = RecoverWorker(
            engine=self.engine,
            source_path=self.source_path,
            dest_dir=self.dest_dir,
            items=selected,
            group_by_type=self.group_by_type_chk.isChecked(),
            preserve_folders=self.preserve_folders_chk.isChecked(),
            parent=self,
        )
        self._recover_worker.progress.connect(
            lambda cur, tot, msg: (
                self.progress_bar.setValue(int((cur * 100) / max(1, tot))),
                self.status_msg_lbl.setText(msg),
            )
        )
        self._recover_worker.finished_recover.connect(self._on_recover_finished)
        self._recover_worker.start()

    def _on_recover_finished(self, recovered: List[str], failures: List[tuple]) -> None:
        self.progress_bar.setValue(100)
        summary = f"Recovered {len(recovered)} file(s) to {self.dest_dir}."
        if failures:
            summary += f"\n{len(failures)} failed:\n" + "\n".join(f"- {n}: {e}" for n, e in failures[:5])
        self.status_msg_lbl.setText(f"Recovered {len(recovered)} file(s) ({len(failures)} failed)")
        QMessageBox.information(self, "Recovery Complete", summary)

    def export_report(self, fmt: str) -> None:
        if not self.all_found:
            QMessageBox.information(self, "No Results", "Run a scan before exporting a report.")
            return
        ext = "json" if fmt == "json" else "csv"
        path, _ = QFileDialog.getSaveFileName(
            self,
            f"Export Scan Report ({ext.upper()})",
            os.path.join(os.path.expanduser("~"), f"titus_recovery_report.{ext}"),
            f"{ext.upper()} Files (*.{ext})",
        )
        if not path:
            return
        stats = self.last_stats or ScanStats(engine_name=self.engine.active_backend_name)
        if fmt == "json":
            export_scan_report_json(path, self.source_path, self.all_found, stats)
        else:
            export_scan_report_csv(path, self.all_found)
        self.status_msg_lbl.setText(f"Exported report to {path}")

    # ------------------------------------------------------------------
    # Chatbot Integration & UI Controls
    # ------------------------------------------------------------------
    def _build_chatbot_context(self) -> RecoveryContext:
        selected_item = None
        rows = self.results_table.selectionModel().selectedRows()
        if rows:
            chk = self.results_table.item(rows[0].row(), 0)
            if chk is not None:
                selected_item = chk.data(Qt.ItemDataRole.UserRole)

        return RecoveryContext(
            source_path=self.source_path,
            dest_dir=self.dest_dir,
            engine_name=self.engine.active_backend_name,
            scanning=bool(self._scan_worker and self._scan_worker.isRunning()),
            drives=self.drives,
            found_files=self.all_found,
            selected_file=selected_item,
            stats=self.last_stats,
        )

    def _handle_chatbot_action(self, action_id: str, payload: dict) -> None:
        if action_id == "filter_category":
            self.search_bar.set_category_index(int(payload.get("category_index", 0)))
        elif action_id == "filter_validation":
            self.search_bar.set_validation_filter(str(payload.get("validation", "ALL")))
        elif action_id == "select_validated":
            self.select_all_validated()
        elif action_id == "clear_filters":
            self.search_bar.reset_filters()
        elif action_id == "open_hex":
            self._focus_hex_inspector()
        elif action_id == "create_demo":
            self.create_demo_image_workflow()

    def _update_ai_status_label(self, provider: str) -> None:
        self.ai_status_lbl.setText(f"AI: {provider}")

    def toggle_chatbot_panel(self) -> None:
        visible = not self.chatbot_panel.isVisible()
        self.chatbot_panel.setVisible(visible)
        self.title_bar.chatbot_btn.setChecked(visible)
        self.tb_chat_btn.setChecked(visible)
        self.act_toggle_chatbot.setChecked(visible)

    def toggle_theme(self) -> None:
        self._dark_mode = not self._dark_mode
        self.setStyleSheet(DARK_STYLESHEET if self._dark_mode else LIGHT_STYLESHEET)

    def _focus_hex_inspector(self) -> None:
        self.inspector.setVisible(True)
        self.act_toggle_inspector.setChecked(True)
        self.inspector.show_hex_tab()

    def _toggle_maximize_restore(self) -> None:
        if self.isMaximized():
            self.showNormal()
            self.title_bar.set_maximized_state(False)
        else:
            self.showMaximized()
            self.title_bar.set_maximized_state(True)

    def open_disk_imager_dialog(self) -> None:
        dlg = DiskImagerDialog(default_source=self.source_path, parent=self)
        dlg.image_created.connect(self.mount_image_path)
        dlg.exec()

    def open_virtual_raid_dialog(self) -> None:
        dlg = VirtualRaidDialog(parent=self)
        dlg.raid_assembled.connect(self.mount_image_path)
        dlg.exec()

    def open_partition_probe_dialog(self) -> None:
        if not self.source_path:
            QMessageBox.information(self, "No Source Selected", "Select a drive or open a disk image first.")
            return
        try:
            data = self.engine.probe_source(self.source_path)
        except Exception as exc:
            QMessageBox.warning(self, "Probe Failed", str(exc))
            return
        dlg = PartitionProbeDialog(data, parent=self)
        dlg.exec()

    def relaunch_elevated(self) -> None:
        if is_admin():
            QMessageBox.information(
                self,
                "Administrator Active",
                "Titus Recovery Software is already running with Administrator privileges.",
            )
            return
        if os.name == "nt":
            if relaunch_as_admin():
                self.close()
                return
            QMessageBox.warning(
                self,
                "Elevation Cancelled",
                "Could not elevate to Administrator. Right-click Titus_Recovery_Software.exe and choose 'Run as administrator'.",
            )
            return
        QMessageBox.information(
            self,
            "Root Privileges Required",
            "On Linux/macOS, launch with `sudo -E python run_recovery.py` to scan raw block devices (/dev/...), or open a .img/.dd disk image.",
        )

    def show_engine_diagnostics(self) -> None:
        backend = self.engine.refresh_backend()
        self.title_bar.set_engine_label(backend)
        msg = (
            f"Active Engine: {backend}\n"
            f"Rust Binary: {self.engine.reclaim_bin or 'Not compiled yet (using built-in Python Carver)'}\n\n"
            "To enable the full native Rust sudo-py-dev/reclaim engine (NTFS MFT, FAT/exFAT, ext3/ext4 journal, 40+ formats):\n"
            "  cd apps/titus_recovery/engine && ./build_engine.sh"
        )
        QMessageBox.information(self, "Engine Diagnostics", msg)

    def show_about_dialog(self) -> None:
        QMessageBox.information(
            self,
            "About Titus Recovery Software",
            "<h3>Titus Recovery Software</h3>"
            "<p>Read-only disk carving, filesystem recovery, sector hex inspection, and AI recovery assistance.</p>"
            "<p><b>Recovery Engine:</b> Powered by <a href='https://github.com/sudo-py-dev/reclaim'>sudo-py-dev/reclaim</a> (MIT) "
            "with built-in Python fallback carver.</p>"
            "<p><b>Workspace Hub:</b> https://github.com/josephithomas/jit</p>",
        )
