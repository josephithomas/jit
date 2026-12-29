"""Dark and Light stylesheets for Titus Recovery Software with full bar and scrollbar styling."""

DARK_STYLESHEET = """
QMainWindow, QWidget#MainShell {
    background-color: #0b0e14;
    color: #e2e8f0;
    font-family: 'Segoe UI', -apple-system, BlinkMacSystemFont, Roboto, sans-serif;
    font-size: 13px;
}

QWidget {
    color: #e2e8f0;
    font-family: 'Segoe UI', -apple-system, BlinkMacSystemFont, Roboto, sans-serif;
}

/* Custom Title Bar */
QWidget#TitusTitleBar {
    background-color: #080a10;
    border-bottom: 1px solid #1e2636;
}

QLabel#TitleBarTitle {
    color: #f8fafc;
    font-size: 13px;
    font-weight: 700;
    letter-spacing: 0.2px;
}

QLabel#TitleBarBadge {
    background-color: #162238;
    color: #60a5fa;
    border: 1px solid #263b5e;
    border-radius: 10px;
    padding: 2px 8px;
    font-size: 11px;
    font-weight: 600;
}

QLabel#TitleBarSource {
    background-color: #111827;
    color: #94a3b8;
    border: 1px solid #1f2937;
    border-radius: 10px;
    padding: 2px 10px;
    font-size: 11px;
}

QPushButton#TitleToolBtn {
    background-color: #131926;
    color: #cbd5e1;
    border: 1px solid #243047;
    border-radius: 6px;
    padding: 4px 10px;
    font-size: 11px;
    font-weight: 600;
}

QPushButton#TitleToolBtn:hover {
    background-color: #1e293b;
    color: #ffffff;
    border-color: #3b82f6;
}

QPushButton#TitleToolBtn:checked {
    background-color: #1d4ed8;
    color: #ffffff;
    border-color: #60a5fa;
}

QPushButton#WinCtrlBtn {
    background: transparent;
    color: #94a3b8;
    border: none;
    border-radius: 4px;
    font-size: 13px;
    font-weight: 600;
    min-width: 30px;
    max-width: 30px;
    min-height: 26px;
    max-height: 26px;
}

QPushButton#WinCtrlBtn:hover {
    background-color: #1e293b;
    color: #ffffff;
}

QPushButton#WinCloseBtn {
    background: transparent;
    color: #94a3b8;
    border: none;
    border-radius: 4px;
    font-size: 13px;
    font-weight: 600;
    min-width: 30px;
    max-width: 30px;
    min-height: 26px;
    max-height: 26px;
}

QPushButton#WinCloseBtn:hover {
    background-color: #dc2626;
    color: #ffffff;
}

/* Menu Bar */
QMenuBar {
    background-color: #0e121b;
    color: #cbd5e1;
    border-bottom: 1px solid #1c2434;
    padding: 2px 6px;
    font-size: 12px;
    font-weight: 500;
}

QMenuBar::item {
    background: transparent;
    padding: 5px 10px;
    border-radius: 4px;
}

QMenuBar::item:selected {
    background-color: #1c2538;
    color: #ffffff;
}

QMenuBar::item:pressed {
    background-color: #263550;
}

QMenu {
    background-color: #121723;
    color: #e2e8f0;
    border: 1px solid #2a364f;
    border-radius: 8px;
    padding: 5px;
    font-size: 12px;
}

QMenu::item {
    padding: 6px 26px 6px 12px;
    border-radius: 5px;
}

QMenu::item:selected {
    background-color: #1e3a5f;
    color: #ffffff;
}

QMenu::separator {
    height: 1px;
    background-color: #243045;
    margin: 4px 8px;
}

/* ToolBar */
QToolBar#MainToolBar {
    background-color: #101521;
    border-bottom: 1px solid #1d2536;
    padding: 5px 8px;
    spacing: 6px;
}

QToolBar#MainToolBar QToolButton {
    background-color: #161d2d;
    color: #e2e8f0;
    border: 1px solid #253149;
    border-radius: 6px;
    padding: 5px 10px;
    font-size: 12px;
    font-weight: 600;
}

QToolBar#MainToolBar QToolButton:hover {
    background-color: #1f2b42;
    border-color: #3b82f6;
    color: #ffffff;
}

QToolBar#MainToolBar QToolButton:checked {
    background-color: #1d4ed8;
    border-color: #60a5fa;
    color: #ffffff;
}

QToolBar#MainToolBar QToolButton:disabled {
    background-color: #111622;
    color: #475569;
    border-color: #1c2434;
}

/* Search Bar */
QWidget#SearchFilterBar {
    background-color: #0f141f;
    border-bottom: 1px solid #1d2536;
}

QLineEdit, QComboBox, QPlainTextEdit, QTextEdit {
    background-color: #141b29;
    color: #f1f5f9;
    border: 1px solid #27344d;
    border-radius: 6px;
    padding: 5px 9px;
    selection-background-color: #2563eb;
}

QLineEdit:focus, QComboBox:focus, QPlainTextEdit:focus {
    border-color: #3b82f6;
}

QComboBox::drop-down {
    border: none;
    width: 20px;
}

QComboBox QAbstractItemView {
    background-color: #141b29;
    color: #f1f5f9;
    border: 1px solid #2f3f5e;
    selection-background-color: #1e3a5f;
}

/* Buttons */
QPushButton {
    background-color: #182133;
    color: #e2e8f0;
    border: 1px solid #2a3752;
    border-radius: 6px;
    padding: 6px 12px;
    font-weight: 600;
    font-size: 12px;
}

QPushButton:hover {
    background-color: #222f47;
    border-color: #3b82f6;
}

QPushButton#PrimaryBtn {
    background-color: #2563eb;
    color: #ffffff;
    border-color: #3b82f6;
}

QPushButton#PrimaryBtn:hover {
    background-color: #1d4ed8;
}

QPushButton#PrimaryBtn:disabled {
    background-color: #1e293b;
    color: #64748b;
    border-color: #283448;
}

QPushButton#SuccessBtn {
    background-color: #059669;
    color: #ffffff;
    border-color: #10b981;
}

QPushButton#SuccessBtn:hover {
    background-color: #047857;
}

QPushButton#SuccessBtn:disabled {
    background-color: #162421;
    color: #4b6b63;
    border-color: #1f332e;
}

QPushButton#DangerBtn {
    background-color: #dc2626;
    color: #ffffff;
    border-color: #ef4444;
}

QPushButton#DangerBtn:hover {
    background-color: #b91c1c;
}

/* Panels & Cards */
QFrame#SidePanel, QFrame#CenterPanel, QFrame#InspectorPanel, QFrame#ChatbotPanel {
    background-color: #0e131d;
    border: 1px solid #1d2536;
    border-radius: 8px;
}

QLabel#SectionHeader {
    color: #93c5fd;
    font-size: 11px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.8px;
}

QLabel#BadgeCount {
    background-color: #162238;
    color: #93c5fd;
    border: 1px solid #263b5e;
    border-radius: 10px;
    padding: 2px 9px;
    font-size: 11px;
    font-weight: 600;
}

/* Tables & Lists */
QTableWidget, QListWidget, QTreeWidget {
    background-color: #0b0f17;
    alternate-background-color: #101622;
    color: #e2e8f0;
    border: 1px solid #1e2738;
    border-radius: 6px;
    gridline-color: #182030;
    selection-background-color: #1e3a5f;
    selection-color: #ffffff;
}

QHeaderView::section {
    background-color: #131926;
    color: #94a3b8;
    border: none;
    border-right: 1px solid #1e2738;
    border-bottom: 1px solid #243047;
    padding: 6px 8px;
    font-size: 11px;
    font-weight: 700;
}

/* Tabs */
QTabWidget::pane {
    border: 1px solid #1e2738;
    border-radius: 6px;
    background-color: #0b0f17;
}

QScrollArea, QWidget#PreviewContainer {
    background-color: #0b0f17;
    color: #e2e8f0;
    border: none;
}

QLabel#PreviewLabel {
    background-color: transparent;
    color: #e2e8f0;
}

QTabBar::tab {
    background-color: #121824;
    color: #94a3b8;
    border: 1px solid #1e2738;
    border-bottom: none;
    padding: 6px 14px;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
    margin-right: 2px;
    font-size: 12px;
    font-weight: 600;
}

QTabBar::tab:selected {
    background-color: #1a2436;
    color: #ffffff;
    border-color: #3b82f6;
}

/* ProgressBar */
QProgressBar {
    background-color: #141b29;
    border: 1px solid #253149;
    border-radius: 5px;
    text-align: center;
    color: #e2e8f0;
    font-size: 11px;
    font-weight: 600;
    min-height: 16px;
    max-height: 16px;
}

QProgressBar::chunk {
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #2563eb, stop:1 #10b981);
    border-radius: 4px;
}

/* Status Bar */
QStatusBar {
    background-color: #080a10;
    color: #cbd5e1;
    border-top: 1px solid #1e2636;
    font-size: 11px;
    padding: 2px 6px;
}

QStatusBar::item {
    border: none;
}

/* ScrollBars (Vertical & Horizontal) */
QScrollBar:vertical {
    background: #0a0e16;
    width: 12px;
    margin: 2px;
    border-radius: 6px;
}

QScrollBar::handle:vertical {
    background: #2b3954;
    min-height: 28px;
    border-radius: 5px;
}

QScrollBar::handle:vertical:hover {
    background: #3b82f6;
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}

QScrollBar:horizontal {
    background: #0a0e16;
    height: 12px;
    margin: 2px;
    border-radius: 6px;
}

QScrollBar::handle:horizontal {
    background: #2b3954;
    min-width: 28px;
    border-radius: 5px;
}

QScrollBar::handle:horizontal:hover {
    background: #3b82f6;
}

QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
    width: 0px;
}

QSplitter::handle {
    background-color: #182030;
}

QSplitter::handle:hover {
    background-color: #3b82f6;
}
"""

LIGHT_STYLESHEET = """
QMainWindow, QWidget#MainShell {
    background-color: #f1f5f9;
    color: #0f172a;
    font-family: 'Segoe UI', -apple-system, BlinkMacSystemFont, Roboto, sans-serif;
    font-size: 13px;
}
QWidget {
    color: #0f172a;
    font-family: 'Segoe UI', -apple-system, BlinkMacSystemFont, Roboto, sans-serif;
}
QWidget#TitusTitleBar {
    background-color: #e2e8f0;
    border-bottom: 1px solid #cbd5e1;
}
QLabel#TitleBarTitle {
    color: #0f172a;
    font-size: 13px;
    font-weight: 700;
}
QLabel#TitleBarBadge {
    background-color: #dbeafe;
    color: #1d4ed8;
    border: 1px solid #93c5fd;
    border-radius: 10px;
    padding: 2px 8px;
    font-size: 11px;
    font-weight: 600;
}
QLabel#TitleBarSource {
    background-color: #ffffff;
    color: #334155;
    border: 1px solid #cbd5e1;
    border-radius: 10px;
    padding: 2px 10px;
    font-size: 11px;
}
QMenuBar {
    background-color: #f8fafc;
    color: #1e293b;
    border-bottom: 1px solid #cbd5e1;
}
QMenuBar::item:selected {
    background-color: #dbeafe;
}
QMenu {
    background-color: #ffffff;
    color: #0f172a;
    border: 1px solid #cbd5e1;
}
QMenu::item:selected {
    background-color: #2563eb;
    color: #ffffff;
}
QToolBar#MainToolBar {
    background-color: #f8fafc;
    border-bottom: 1px solid #cbd5e1;
    padding: 5px 8px;
    spacing: 6px;
}
QToolBar#MainToolBar QToolButton {
    background-color: #ffffff;
    color: #0f172a;
    border: 1px solid #cbd5e1;
    border-radius: 6px;
    padding: 5px 10px;
    font-size: 12px;
    font-weight: 600;
}
QWidget#SearchFilterBar {
    background-color: #f8fafc;
    border-bottom: 1px solid #cbd5e1;
}
QLineEdit, QComboBox, QPlainTextEdit, QTextEdit {
    background-color: #ffffff;
    color: #0f172a;
    border: 1px solid #cbd5e1;
    border-radius: 6px;
    padding: 5px 9px;
}
QPushButton {
    background-color: #ffffff;
    color: #0f172a;
    border: 1px solid #cbd5e1;
    border-radius: 6px;
    padding: 6px 12px;
    font-weight: 600;
    font-size: 12px;
}
QPushButton#PrimaryBtn {
    background-color: #2563eb;
    color: #ffffff;
    border-color: #1d4ed8;
}
QPushButton#SuccessBtn {
    background-color: #059669;
    color: #ffffff;
    border-color: #047857;
}
QPushButton#DangerBtn {
    background-color: #dc2626;
    color: #ffffff;
    border-color: #b91c1c;
}
QFrame#SidePanel, QFrame#CenterPanel, QFrame#InspectorPanel, QFrame#ChatbotPanel {
    background-color: #ffffff;
    border: 1px solid #cbd5e1;
    border-radius: 8px;
}
QLabel#SectionHeader {
    color: #1d4ed8;
    font-size: 11px;
    font-weight: 700;
    text-transform: uppercase;
}
QLabel#BadgeCount {
    background-color: #dbeafe;
    color: #1d4ed8;
    border: 1px solid #93c5fd;
    border-radius: 10px;
    padding: 2px 9px;
    font-size: 11px;
    font-weight: 600;
}
QTableWidget, QListWidget, QTreeWidget {
    background-color: #ffffff;
    alternate-background-color: #f8fafc;
    color: #0f172a;
    border: 1px solid #cbd5e1;
    selection-background-color: #dbeafe;
    selection-color: #0f172a;
}
QHeaderView::section {
    background-color: #f1f5f9;
    color: #334155;
    border: none;
    border-right: 1px solid #cbd5e1;
    border-bottom: 1px solid #cbd5e1;
    padding: 6px 8px;
    font-size: 11px;
    font-weight: 700;
}
QStatusBar {
    background-color: #e2e8f0;
    color: #0f172a;
    border-top: 1px solid #cbd5e1;
    font-size: 11px;
}
QScrollBar:vertical {
    background: #e2e8f0;
    width: 12px;
    border-radius: 6px;
}
QScrollBar::handle:vertical {
    background: #94a3b8;
    min-height: 28px;
    border-radius: 5px;
}
QScrollBar:horizontal {
    background: #e2e8f0;
    height: 12px;
    border-radius: 6px;
}
QScrollBar::handle:horizontal {
    background: #94a3b8;
    min-width: 28px;
    border-radius: 5px;
}
QScrollArea, QWidget#PreviewContainer {
    background-color: #ffffff;
    color: #0f172a;
    border: none;
}
QLabel#PreviewLabel {
    background-color: transparent;
    color: #0f172a;
}
"""
