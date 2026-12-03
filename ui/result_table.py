import os
import subprocess
from typing import List, Optional, Dict
from PySide6.QtCore import Qt, Signal, QFileInfo
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QTableWidget, QTableWidgetItem, QHeaderView, QFileIconProvider, QApplication,
    QAbstractItemView
)

from core.everything_client import EverythingResult
from core.shell_menu import show_native_context_menu
from core.logger import get_logger

logger = get_logger()


class ResultTable(QTableWidget):
    """
    Table widget displaying search results with system icons,
    native context menu, sorting, and keyboard navigation.
    Optimized with batch updates to ensure fluid 60fps rendering.
    """

    item_executed = Signal(EverythingResult)
    escape_pressed = Signal()
    up_at_top = Signal()
    left_arrow_pressed = Signal()

    COL_NAME = 0
    COL_PATH = 1
    COL_SIZE = 2
    COL_DATE = 3

    def __init__(self, parent=None):
        super().__init__(parent)
        self._results: List[EverythingResult] = []
        self._icon_provider = QFileIconProvider()
        self._icon_cache: Dict[str, QIcon] = {}

        self._setup_ui()

    def _setup_ui(self):
        self.setColumnCount(4)
        self.setHorizontalHeaderLabels(["名称", "所在路径", "大小", "修改时间"])
        self.setAlternatingRowColors(True)
        self.setProperty("pane_focused", "false")
        self.setSelectionBehavior(QTableWidget.SelectRows)
        self.setSelectionMode(QTableWidget.SingleSelection)
        self.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.setShowGrid(False)
        self.setWordWrap(False)
        self.verticalHeader().setVisible(False)
        self.verticalHeader().setDefaultSectionSize(28)

        # Header sizing
        header = self.horizontalHeader()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(self.COL_NAME, QHeaderView.Interactive)
        header.setSectionResizeMode(self.COL_PATH, QHeaderView.Stretch)
        header.setSectionResizeMode(self.COL_SIZE, QHeaderView.Interactive)
        header.setSectionResizeMode(self.COL_DATE, QHeaderView.Interactive)

        self.setColumnWidth(self.COL_NAME, 300)
        self.setColumnWidth(self.COL_SIZE, 90)
        self.setColumnWidth(self.COL_DATE, 150)

        # Connect double click
        self.cellDoubleClicked.connect(self._on_cell_double_clicked)

        # Enable sorting indicator
        header.setSortIndicatorShown(True)
        header.sectionClicked.connect(self._on_header_clicked)

        self._sort_column = self.COL_DATE
        self._sort_order = Qt.DescendingOrder

    def _get_file_icon(self, file_path: str, is_folder: bool) -> QIcon:
        """Retrieves and caches file icons based on extension for high performance."""
        if is_folder:
            if "folder" not in self._icon_cache:
                self._icon_cache["folder"] = self._icon_provider.icon(QFileIconProvider.Folder)
            return self._icon_cache["folder"]

        _, ext = os.path.splitext(file_path.lower())
        if ext in self._icon_cache:
            return self._icon_cache[ext]

        fi = QFileInfo(file_path)
        icon = self._icon_provider.icon(fi)
        if not icon.isNull():
            self._icon_cache[ext] = icon
            return icon

        if "file" not in self._icon_cache:
            self._icon_cache["file"] = self._icon_provider.icon(QFileIconProvider.File)
        return self._icon_cache["file"]

    def set_results(self, results: List[EverythingResult]):
        """Populates the table with search results using fast batch updates."""
        self._results = results

        # Disable rendering and signals during mass insertion
        self.setUpdatesEnabled(False)
        self.blockSignals(True)

        try:
            item_flags = Qt.ItemIsSelectable | Qt.ItemIsEnabled
            self.setRowCount(len(results))
            for row, item in enumerate(results):
                # 1. Name Column with Cached Icon
                icon = self._get_file_icon(item.full_path, item.is_folder)
                name_widget = QTableWidgetItem(icon, item.filename)
                name_widget.setFlags(item_flags)
                name_widget.setData(Qt.UserRole, item)
                self.setItem(row, self.COL_NAME, name_widget)

                # 2. Path Column
                path_widget = QTableWidgetItem(item.path)
                path_widget.setFlags(item_flags)
                path_widget.setToolTip(item.full_path)
                self.setItem(row, self.COL_PATH, path_widget)

                # 3. Size Column
                size_widget = QTableWidgetItem(item.formatted_size)
                size_widget.setFlags(item_flags)
                size_widget.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                size_widget.setData(Qt.UserRole, item.size)
                self.setItem(row, self.COL_SIZE, size_widget)

                # 4. Modified Time Column
                date_widget = QTableWidgetItem(item.formatted_modified)
                date_widget.setFlags(item_flags)
                date_widget.setTextAlignment(Qt.AlignCenter | Qt.AlignVCenter)
                self.setItem(row, self.COL_DATE, date_widget)

            if results:
                self.selectRow(0)
        finally:
            self.blockSignals(False)
            self.setUpdatesEnabled(True)

    def get_selected_result(self) -> Optional[EverythingResult]:
        """Returns the currently selected EverythingResult, if any."""
        current_row = self.currentRow()
        if 0 <= current_row < len(self._results):
            name_item = self.item(current_row, self.COL_NAME)
            if name_item:
                return name_item.data(Qt.UserRole)
        return None

    def select_first_row(self):
        self.setFocus()
        if self.rowCount() > 0:
            self.setCurrentCell(0, 0)
            self.selectRow(0)

    def open_first_item(self):
        """Selects and immediately opens the first result item."""
        if self.rowCount() > 0:
            self.setCurrentCell(0, 0)
            self.selectRow(0)
            self.open_selected_item()

    def locate_first_item_in_explorer(self):
        """Selects and locates the first result item in Windows Explorer."""
        if self.rowCount() > 0:
            self.setCurrentCell(0, 0)
            self.selectRow(0)
            self.locate_selected_item_in_explorer()

    def _on_cell_double_clicked(self, row: int, column: int):
        self.open_selected_item()

    def open_selected_item(self):
        """Opens the selected file/folder with the default system association."""
        item = self.get_selected_result()
        if item and os.path.exists(item.full_path):
            try:
                logger.info(f"Opening file: {item.full_path}")
                os.startfile(item.full_path)
                self.item_executed.emit(item)
            except Exception as e:
                logger.error(f"Error opening file {item.full_path}: {e}", exc_info=True)

    def locate_selected_item_in_explorer(self):
        """Opens Windows Explorer and highlights/selects the file."""
        item = self.get_selected_result()
        if item and os.path.exists(item.full_path):
            try:
                norm = os.path.normpath(item.full_path)
                logger.info(f"Locating in Explorer: {norm}")
                subprocess.Popen(f'explorer.exe /select,"{norm}"', shell=True)
            except Exception as e:
                logger.error(f"Error locating in explorer {item.full_path}: {e}", exc_info=True)

    def contextMenuEvent(self, event):
        """Handles right click to invoke authentic Windows Shell native menu."""
        item = self.get_selected_result()
        if not item or not os.path.exists(item.full_path):
            return

        top_win = self.window()
        hwnd = int(top_win.winId()) if top_win else int(self.winId())
        global_pos = event.globalPos()
        logger.debug(f"Opening native context menu for {item.full_path} on HWND {hwnd}")
        show_native_context_menu(hwnd, item.full_path, global_pos)
        event.accept()

    def keyPressEvent(self, event):
        key = event.key()
        modifiers = event.modifiers()

        if key in (Qt.Key_Return, Qt.Key_Enter):
            if modifiers & Qt.ControlModifier:
                # Ctrl + Enter: Locate and highlight in Windows Explorer
                self.locate_selected_item_in_explorer()
            else:
                # Enter: Open directly with default association
                self.open_selected_item()
            event.accept()

        elif key == Qt.Key_Escape:
            self.escape_pressed.emit()
            event.accept()

        elif key == Qt.Key_Up and self.currentRow() == 0:
            self.up_at_top.emit()
            event.accept()

        elif key == Qt.Key_Left and not (modifiers & (Qt.ControlModifier | Qt.AltModifier)):
            if self.horizontalScrollBar().value() == 0:
                self.left_arrow_pressed.emit()
                event.accept()
            else:
                super().keyPressEvent(event)

        elif modifiers & Qt.ControlModifier and key == Qt.Key_C:
            # Ctrl+C copy full path
            item = self.get_selected_result()
            if item:
                QApplication.clipboard().setText(item.full_path)
                logger.debug(f"Copied path to clipboard: {item.full_path}")
            event.accept()

        else:
            super().keyPressEvent(event)

    def focusInEvent(self, event):
        super().focusInEvent(event)
        self.setProperty("pane_focused", "true")
        self.style().unpolish(self)
        self.style().polish(self)

    def focusOutEvent(self, event):
        super().focusOutEvent(event)
        self.setProperty("pane_focused", "false")
        self.style().unpolish(self)
        self.style().polish(self)

    def _on_header_clicked(self, logical_index: int):
        """Custom sort handler for numeric size and datetime."""
        if logical_index == self._sort_column:
            self._sort_order = (
                Qt.AscendingOrder if self._sort_order == Qt.DescendingOrder else Qt.DescendingOrder
            )
        else:
            self._sort_column = logical_index
            self._sort_order = Qt.AscendingOrder

        reverse = (self._sort_order == Qt.DescendingOrder)

        if logical_index == self.COL_NAME:
            self._results.sort(key=lambda r: r.filename.lower(), reverse=reverse)
        elif logical_index == self.COL_PATH:
            self._results.sort(key=lambda r: r.path.lower(), reverse=reverse)
        elif logical_index == self.COL_SIZE:
            self._results.sort(key=lambda r: r.size, reverse=reverse)
        elif logical_index == self.COL_DATE:
            self._results.sort(key=lambda r: r.modified_time or "", reverse=reverse)

        self.set_results(self._results)
        self.horizontalHeader().setSortIndicator(self._sort_column, self._sort_order)
