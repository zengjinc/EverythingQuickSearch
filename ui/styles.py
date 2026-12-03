"""
Modern Windows 11 Fluent Light Theme Stylesheet for Everything Filter Tool.
Clean, high-contrast, elegant white background with modern blue accents.
"""

APP_STYLESHEET = """
/* Global Application Style */
QWidget {
    font-family: "Segoe UI", "Microsoft YaHei", -apple-system, sans-serif;
    font-size: 13px;
    color: #1e293b;
    background-color: #ffffff;
}

/* Main Window */
QMainWindow {
    background-color: #f8fafc;
}

/* Sidebar Widget */
#SidebarWidget {
    background-color: #f8fafc;
    border-right: 1px solid #e2e8f0;
}

#SidebarTitle {
    font-weight: 700;
    font-size: 13px;
    color: #334155;
    background: transparent;
}

QPushButton#SidebarAddBtn, QPushButton#SidebarCollapseBtn {
    background-color: transparent;
    color: #64748b;
    border: none;
    border-radius: 4px;
    font-size: 13px;
    font-weight: bold;
    padding: 2px;
}
QPushButton#SidebarAddBtn:hover, QPushButton#SidebarCollapseBtn:hover {
    background-color: #e2e8f0;
    color: #0f172a;
}

#SidebarScrollArea {
    background-color: transparent;
    border: none;
}
#SidebarContainer {
    background-color: transparent;
}

/* Sidebar Tag Item */
QPushButton#SidebarTagItem, QPushButton.sidebar-tag-item {
    background-color: transparent;
    color: #334155;
    border: none;
    border-radius: 6px;
    text-align: left;
    padding: 7px 26px 7px 12px;
    font-size: 13px;
    font-weight: 500;
}

QPushButton#SidebarTagItem:hover, QPushButton.sidebar-tag-item:hover {
    background-color: #f1f5f9;
    color: #0f172a;
}

/* Active Tag Item - Inactive / Blurred state (focus is elsewhere) */
QPushButton#SidebarTagItem[active="true"], QPushButton.sidebar-tag-item[active="true"] {
    background-color: #f1f5f9;
    color: #475569;
    font-weight: 600;
    border-left: 3.5px solid #94a3b8;
    border-top-left-radius: 0px;
    border-bottom-left-radius: 0px;
}

/* Active Tag Item - Focused state (user is navigating tags in left pane) */
QPushButton#SidebarTagItem[active="true"]:focus, QPushButton.sidebar-tag-item[active="true"]:focus {
    background-color: #2563eb;
    color: #ffffff;
    font-weight: 600;
    border-left: 3.5px solid #1d4ed8;
    border-top-left-radius: 0px;
    border-bottom-left-radius: 0px;
}

/* Close button on focused active tag item */
QPushButton#SidebarTagItem[active="true"]:focus QPushButton#TagCloseBtn {
    color: #bfdbfe;
}
QPushButton#SidebarTagItem[active="true"]:focus QPushButton#TagCloseBtn:hover {
    background-color: #ef4444;
    color: #ffffff;
}

/* Expand Sidebar Button */
QPushButton#ExpandSidebarBtn {
    background-color: #f1f5f9;
    color: #334155;
    border: 1px solid #cbd5e1;
    border-radius: 6px;
    padding: 6px 12px;
    font-size: 12px;
    font-weight: 600;
}
QPushButton#ExpandSidebarBtn:hover {
    background-color: #e2e8f0;
    color: #0f172a;
}

/* Tag Close Button */
QPushButton#TagCloseBtn {
    background-color: transparent;
    color: #94a3b8;
    border: none;
    border-radius: 8px;
    font-size: 10px;
    font-weight: bold;
}
QPushButton#TagCloseBtn:hover {
    background-color: #ef4444;
    color: #ffffff;
}

/* Exit App Button */
QPushButton#ExitAppBtn {
    background-color: #f8fafc;
    color: #475569;
    border: 1px solid #cbd5e1;
    border-radius: 6px;
    padding: 5px 12px;
    font-size: 12px;
    font-weight: 500;
}

QPushButton#ExitAppBtn:hover {
    background-color: #fee2e2;
    border-color: #fca5a5;
    color: #dc2626;
    font-weight: 600;
}

QPushButton#ExitAppBtn:pressed {
    background-color: #fecaca;
}

/* Search Bar */
#SearchBarContainer {
    background-color: #ffffff;
    border: 1px solid #cbd5e1;
    border-radius: 8px;
    padding: 3px 10px;
}

#SearchBarContainer:focus-within {
    border: 1.5px solid #2563eb;
    background-color: #ffffff;
}

QLineEdit#SearchInput {
    background: transparent;
    border: none;
    color: #0f172a;
    font-size: 14px;
    padding: 7px 6px;
    selection-background-color: #2563eb;
    selection-color: #ffffff;
}

QLineEdit#SearchInput:placeholder {
    color: #94a3b8;
}

/* Clear Button in Search Bar */
QPushButton#ClearSearchBtn {
    background: transparent;
    border: none;
    color: #94a3b8;
    font-weight: bold;
    font-size: 14px;
    border-radius: 12px;
    padding: 4px;
}

QPushButton#ClearSearchBtn:hover {
    color: #dc2626;
    background-color: #fee2e2;
}

/* Result Table */
QTableWidget {
    background-color: #ffffff;
    alternate-background-color: #f8fafc;
    border: 1px solid #e2e8f0;
    border-radius: 8px;
    gridline-color: transparent;
    selection-background-color: #2563eb;
    selection-color: #ffffff;
    outline: none;
}

QTableWidget::item {
    padding: 6px 8px;
    border-bottom: 1px solid #f1f5f9;
    color: #1e293b;
}

/* Focused table: vibrant blue selected row */
QTableWidget[pane_focused="true"]::item:selected {
    background-color: #2563eb;
    color: #ffffff;
}

/* Inactive / blurred table: muted soft grey selected row (Windows Explorer / macOS standard) */
QTableWidget[pane_focused="false"]::item:selected, QTableWidget::item:selected {
    background-color: #e2e8f0;
    color: #334155;
}

QTableWidget::item:hover:!selected {
    background-color: #f1f5f9;
}

/* Table Header */
QHeaderView::section {
    background-color: #f8fafc;
    color: #475569;
    font-weight: 600;
    font-size: 12px;
    border: none;
    border-bottom: 1px solid #e2e8f0;
    padding: 8px;
}

QHeaderView::section:hover {
    background-color: #f1f5f9;
    color: #0f172a;
}

/* Scrollbars */
QScrollBar:vertical {
    border: none;
    background: #f8fafc;
    width: 8px;
    margin: 0px;
    border-radius: 4px;
}

QScrollBar::handle:vertical {
    background: #cbd5e1;
    min-height: 25px;
    border-radius: 4px;
}

QScrollBar::handle:vertical:hover {
    background: #94a3b8;
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}

QScrollBar:horizontal {
    border: none;
    background: #f8fafc;
    height: 8px;
    margin: 0px;
    border-radius: 4px;
}

QScrollBar::handle:horizontal {
    background: #cbd5e1;
    min-width: 25px;
    border-radius: 4px;
}

QScrollBar::handle:horizontal:hover {
    background: #94a3b8;
}

QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
    width: 0px;
}

/* Status / Footer Bar */
#StatusBarWidget {
    background-color: #f8fafc;
    border-top: 1px solid #e2e8f0;
    padding: 6px 12px;
}

QLabel#StatusText {
    color: #334155;
    font-size: 12px;
    font-weight: 500;
}

QLabel#StatusHint {
    color: #64748b;
    font-size: 11px;
}

/* Dialog Styles (Tag Add/Edit) */
QDialog {
    background-color: #ffffff;
}

QLabel {
    color: #0f172a;
}

QLineEdit, QComboBox {
    background-color: #ffffff;
    border: 1px solid #cbd5e1;
    border-radius: 6px;
    color: #0f172a;
    padding: 8px 12px;
}

QLineEdit:focus, QComboBox:focus {
    border: 1.5px solid #2563eb;
    background-color: #ffffff;
}

QComboBox::drop-down {
    border: none;
    padding-right: 8px;
}

QPushButton[class="primary-btn"], QPushButton.primary-btn {
    background-color: #2563eb;
    color: #ffffff;
    font-weight: 600;
    border: none;
    border-radius: 6px;
    padding: 9px 22px;
    font-size: 13px;
}

QPushButton[class="primary-btn"]:hover, QPushButton.primary-btn:hover {
    background-color: #1d4ed8;
}

QPushButton[class="secondary-btn"], QPushButton.secondary-btn {
    background-color: #f8fafc;
    color: #334155;
    border: 1px solid #cbd5e1;
    border-radius: 6px;
    padding: 9px 20px;
    font-size: 13px;
    font-weight: 500;
}

QPushButton[class="secondary-btn"]:hover, QPushButton.secondary-btn:hover {
    background-color: #f1f5f9;
    color: #0f172a;
    border-color: #94a3b8;
}

/* Preset Pill Buttons in Dialog */
QPushButton[class="preset-pill"], QPushButton.preset-pill {
    background-color: #f8fafc;
    color: #334155;
    border: 1px solid #cbd5e1;
    border-radius: 6px;
    padding: 5px 10px;
    font-size: 12px;
    font-weight: 500;
}

QPushButton[class="preset-pill"]:hover, QPushButton.preset-pill:hover {
    background-color: #eff6ff;
    border-color: #3b82f6;
    color: #1d4ed8;
    font-weight: 600;
}

QPushButton[class="preset-pill"]:pressed, QPushButton.preset-pill:pressed {
    background-color: #dbeafe;
    border-color: #2563eb;
}

/* Popup Menus */
QMenu {
    background-color: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 8px;
    padding: 6px;
    color: #1e293b;
}

QMenu::item {
    padding: 6px 20px 6px 10px;
    border-radius: 4px;
}

QMenu::item:selected {
    background-color: #f1f5f9;
    color: #0f172a;
}

QMenu::separator {
    height: 1px;
    background-color: #e2e8f0;
    margin: 4px 6px;
}
"""
