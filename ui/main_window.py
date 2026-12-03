import os
import sys
import time
import ctypes
from ctypes import wintypes
from typing import Optional, Dict, Any, List

from PySide6.QtCore import Qt, QTimer, QThread, Signal, QEvent
from PySide6.QtGui import QIcon, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QSystemTrayIcon, QMenu, QMessageBox, QApplication
)

import win32con

from core.config_manager import ConfigManager
from core.everything_client import EverythingClient, EverythingResult
from core.hotkey import GlobalHotkeyManager
from core.logger import get_logger, get_log_file_path
from ui.tag_bar import TagSidebar, TagBar
from ui.search_bar import SearchBar
from ui.result_table import ResultTable
from ui.tag_dialog import TagDialog
from ui.styles import APP_STYLESHEET

logger = get_logger()
user32 = ctypes.windll.user32
SW_RESTORE = 9
HOTKEY_ID_MAIN = 0xA001


class SearchWorker(QThread):
    """
    Background worker thread to perform search queries without ever
    blocking or freezing the Qt main GUI event loop.
    """

    search_finished = Signal(list, float, str, int)  # results, elapsed_ms, engine_name, request_id
    search_failed = Signal(str, int)                  # error_msg, request_id

    def __init__(
        self,
        client: EverythingClient,
        tag_path: str,
        extensions: str,
        keyword: str,
        sort_mode: str,
        request_id: int,
        parent=None
    ):
        super().__init__(parent)
        self.client = client
        self.tag_path = tag_path
        self.extensions = extensions
        self.keyword = keyword
        self.sort_mode = sort_mode
        self.request_id = request_id
        self._is_aborted = False

    def abort(self):
        self._is_aborted = True

    def run(self):
        t0 = time.time()
        logger.debug(f"[Worker #{self.request_id}] Query started for '{self.tag_path}'")
        try:
            results, engine_name = self.client.query(
                tag_path=self.tag_path,
                extensions=self.extensions,
                keyword=self.keyword,
                max_results=3000,
                sort_mode=self.sort_mode
            )
            elapsed_ms = (time.time() - t0) * 1000
            if not self._is_aborted:
                logger.debug(f"[Worker #{self.request_id}] Query done in {elapsed_ms:.1f}ms ({len(results)} items)")
                self.search_finished.emit(results, elapsed_ms, engine_name, self.request_id)
        except Exception as e:
            logger.error(f"[Worker #{self.request_id}] Query failed with exception: {e}", exc_info=True)
            if not self._is_aborted:
                self.search_failed.emit(str(e), self.request_id)


class MainWindow(QMainWindow):
    """
    Main application window implementing global hotkey activation,
    system tray minimization, capsule tag switching, and non-blocking search.
    """

    def __init__(self, config_manager: ConfigManager, everything_client: EverythingClient):
        super().__init__()
        self.config = config_manager
        self.client = everything_client
        self.hotkey_mgr: Optional[GlobalHotkeyManager] = None
        self._first_minimize_tip_shown = False

        self._current_request_id = 0
        self._active_worker: Optional[SearchWorker] = None

        self._setup_ui()
        self._init_system_tray()
        self._init_shortcuts()
        self._restore_window_state()

        # Install global application event filter for auto-focusing non-shortcut input
        app_inst = QApplication.instance()
        if app_inst:
            app_inst.installEventFilter(self)

        # Connect tag events
        self.sidebar.tag_selected.connect(self._on_tag_selected)
        self.sidebar.tag_edit_requested.connect(self._on_edit_tag)
        self.sidebar.tag_clone_requested.connect(self._on_clone_tag)
        self.sidebar.tag_delete_requested.connect(self._on_delete_tag)
        self.sidebar.tags_reordered.connect(self._on_tags_reordered)
        self.sidebar.add_tag_requested.connect(self._on_add_tag)
        self.sidebar.collapse_requested.connect(self.toggle_sidebar)
        self.sidebar.right_arrow_pressed.connect(self.result_table.select_first_row)

        # Connect search events
        self.search_bar.search_text_changed.connect(self._on_search_changed)
        self.search_bar.return_pressed.connect(self._on_search_return_pressed)
        self.search_bar.ctrl_return_pressed.connect(self._on_search_ctrl_return_pressed)
        self.search_bar.down_arrow_pressed.connect(self.result_table.select_first_row)
        self.search_bar.escape_pressed.connect(self.hide_to_tray)

        # Connect table events
        self.result_table.escape_pressed.connect(self.hide_to_tray)
        self.result_table.up_at_top.connect(self.search_bar.set_focus)
        self.result_table.left_arrow_pressed.connect(self.sidebar.focus_active_tag)

        # Initial load
        self.sidebar.set_tags(self.config.tags)

        # Kick off initial query asynchronously
        QTimer.singleShot(60, self.refresh_search)

    def _setup_ui(self):
        self.setWindowTitle("Everything快搜")
        self.setStyleSheet(APP_STYLESHEET)

        if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
            icon_path = os.path.join(sys._MEIPASS, "assets", "app.ico")
        else:
            icon_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "app.ico")
        if os.path.exists(icon_path):
            self.app_icon = QIcon(icon_path)
            self.setWindowIcon(self.app_icon)
        else:
            self.app_icon = QIcon()

        central_widget = QWidget(self)
        self.setCentralWidget(central_widget)

        root_layout = QHBoxLayout(central_widget)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # 1. Left Sidebar
        self.sidebar = TagSidebar(central_widget)
        self.tag_bar = self.sidebar  # alias for backwards compatibility
        root_layout.addWidget(self.sidebar)

        # 2. Right Content Area
        right_widget = QWidget(central_widget)
        right_layout = QVBoxLayout(right_widget)
        right_layout.setContentsMargins(14, 12, 14, 8)
        right_layout.setSpacing(8)

        # Top Search Row: [ ☰ 标签 ] [ Search Bar ... ] [ 🚪 退出程序 ]
        search_row = QHBoxLayout()
        search_row.setSpacing(8)

        self.expand_sidebar_btn = QPushButton("☰ 标签", right_widget)
        self.expand_sidebar_btn.setObjectName("ExpandSidebarBtn")
        self.expand_sidebar_btn.setToolTip("展开快捷标签侧边栏 (Ctrl+B)")
        self.expand_sidebar_btn.setFixedHeight(36)
        self.expand_sidebar_btn.setCursor(Qt.PointingHandCursor)
        self.expand_sidebar_btn.clicked.connect(self.toggle_sidebar)
        self.expand_sidebar_btn.hide()

        self.search_bar = SearchBar(parent=right_widget)

        self.exit_btn = QPushButton("🚪 退出程序", right_widget)
        self.exit_btn.setObjectName("ExitAppBtn")
        self.exit_btn.setFixedHeight(36)
        self.exit_btn.setCursor(Qt.PointingHandCursor)
        self.exit_btn.setToolTip("完全退出程序（不再在后台常驻）")
        self.exit_btn.clicked.connect(self._on_request_exit)

        search_row.addWidget(self.expand_sidebar_btn, 0)
        search_row.addWidget(self.search_bar, 1)
        search_row.addWidget(self.exit_btn, 0)
        right_layout.addLayout(search_row)

        # Result Table
        self.result_table = ResultTable(right_widget)
        right_layout.addWidget(self.result_table, 1)

        # Status Bar Widget
        self.status_widget = QWidget(right_widget)
        self.status_widget.setObjectName("StatusBarWidget")
        status_layout = QHBoxLayout(self.status_widget)
        status_layout.setContentsMargins(8, 4, 8, 4)

        self.status_text = QLabel("准备就绪", self.status_widget)
        self.status_text.setObjectName("StatusText")

        self.status_hint = QLabel(
            "Ctrl+J/K 或 Alt+1~9 切换标签 | Ctrl+B 侧栏 | Ctrl+回车 定位 | Esc 最小化",
            self.status_widget
        )
        self.status_hint.setObjectName("StatusHint")
        self.status_hint.setAlignment(Qt.AlignRight)

        status_layout.addWidget(self.status_text, 1)
        status_layout.addWidget(self.status_hint, 2)
        right_layout.addWidget(self.status_widget)

        root_layout.addWidget(right_widget, 1)

    def _init_system_tray(self):
        """Initializes Windows System Tray icon and context menu."""
        self.tray_icon = QSystemTrayIcon(self)
        self.tray_icon.setIcon(self.app_icon)
        hotkey_str = self.config.hotkey

        self.tray_icon.setToolTip(f"Everything快搜 ({hotkey_str})")

        tray_menu = QMenu(self)
        show_action = tray_menu.addAction("🖥️  显示主界面")
        show_action.triggered.connect(self.activate_and_show)

        reload_action = tray_menu.addAction("🔄  重新载入配置")
        reload_action.triggered.connect(self._reload_config)

        log_action = tray_menu.addAction("📄  查看运行日志 (app.log)")
        log_action.triggered.connect(self._open_log_file)

        tray_menu.addSeparator()

        about_action = tray_menu.addAction("ℹ️  关于 Everything快搜")
        about_action.triggered.connect(self._show_about)

        exit_action = tray_menu.addAction("❌  退出程序")
        exit_action.triggered.connect(self.force_exit)

        self.tray_icon.setContextMenu(tray_menu)
        self.tray_icon.activated.connect(self._on_tray_activated)
        self.tray_icon.show()

    def _open_log_file(self):
        """Opens app.log in the default text editor."""
        log_path = get_log_file_path()
        if os.path.exists(log_path):
            try:
                os.startfile(log_path)
            except Exception as e:
                logger.error(f"Could not open log file: {e}")
        else:
            QMessageBox.information(self, "提示", f"日志文件尚未生成：\n{log_path}")

    def _init_shortcuts(self):
        """Initializes internal keyboard shortcuts (Ctrl+J/K, Alt+1..9, Ctrl+F, Ctrl+B)."""
        for i in range(1, 10):
            shortcut = QShortcut(QKeySequence(f"Alt+{i}"), self)
            shortcut.activated.connect(lambda idx=i - 1: self.sidebar.select_tag_by_index(idx))

        sc_search = QShortcut(QKeySequence("Ctrl+F"), self)
        sc_search.activated.connect(self.search_bar.set_focus)

        sc_sidebar = QShortcut(QKeySequence("Ctrl+B"), self)
        sc_sidebar.activated.connect(self.toggle_sidebar)

        # Global tag switching shortcuts: Ctrl+J / Ctrl+K, Alt+J / Alt+K, Alt+Down / Alt+Up, Ctrl+Tab
        sc_ctrl_j = QShortcut(QKeySequence("Ctrl+J"), self)
        sc_ctrl_j.activated.connect(lambda: self.sidebar.select_next_tag(set_focus=False))

        sc_ctrl_k = QShortcut(QKeySequence("Ctrl+K"), self)
        sc_ctrl_k.activated.connect(lambda: self.sidebar.select_prev_tag(set_focus=False))

        sc_next_j = QShortcut(QKeySequence("Alt+J"), self)
        sc_next_j.activated.connect(lambda: self.sidebar.select_next_tag(set_focus=False))

        sc_prev_k = QShortcut(QKeySequence("Alt+K"), self)
        sc_prev_k.activated.connect(lambda: self.sidebar.select_prev_tag(set_focus=False))

        sc_next_down = QShortcut(QKeySequence("Alt+Down"), self)
        sc_next_down.activated.connect(lambda: self.sidebar.select_next_tag(set_focus=False))

        sc_prev_up = QShortcut(QKeySequence("Alt+Up"), self)
        sc_prev_up.activated.connect(lambda: self.sidebar.select_prev_tag(set_focus=False))

        sc_ctrl_tab = QShortcut(QKeySequence("Ctrl+Tab"), self)
        sc_ctrl_tab.activated.connect(lambda: self.sidebar.select_next_tag(set_focus=False))

        sc_ctrl_shift_tab = QShortcut(QKeySequence("Ctrl+Shift+Tab"), self)
        sc_ctrl_shift_tab.activated.connect(lambda: self.sidebar.select_prev_tag(set_focus=False))

        # Focus tag sidebar: Alt+T
        sc_focus_tags = QShortcut(QKeySequence("Alt+T"), self)
        sc_focus_tags.activated.connect(self.sidebar.focus_active_tag)

    def _is_shortcut_or_navigation_key(self, event, watched) -> bool:
        """Determines if the given key event is a shortcut or navigation command that should not be redirected."""
        key = event.key()
        modifiers = event.modifiers()

        # Pure modifier keys (Shift, Ctrl, Alt, Meta/Win, CapsLock, NumLock, ScrollLock, etc.)
        if key in (
            Qt.Key_Shift, Qt.Key_Control, Qt.Key_Alt, Qt.Key_Meta,
            Qt.Key_AltGr, Qt.Key_CapsLock, Qt.Key_NumLock, Qt.Key_ScrollLock
        ):
            return True

        # Any Alt combination is a shortcut (e.g. Alt+1..9, Alt+F4)
        if bool(modifiers & Qt.AltModifier):
            return True

        # Ctrl combinations (e.g. Ctrl+C copy, Ctrl+F, Ctrl+B, Ctrl+Enter, Ctrl+Q)
        # We allow Ctrl+V to fall through to auto-focus and paste into the search input
        if bool(modifiers & Qt.ControlModifier):
            if key != Qt.Key_V:
                return True

        # Function keys (F1 ~ F24)
        if Qt.Key_F1 <= key <= Qt.Key_F24:
            return True

        # Navigation and standard system control keys
        if key in (
            Qt.Key_Escape, Qt.Key_Tab, Qt.Key_Backtab,
            Qt.Key_Up, Qt.Key_Down, Qt.Key_Left, Qt.Key_Right,
            Qt.Key_PageUp, Qt.Key_PageDown, Qt.Key_Home, Qt.Key_End,
            Qt.Key_Insert, Qt.Key_Delete, Qt.Key_Pause, Qt.Key_Print,
            Qt.Key_Menu
        ):
            return True

        # Return / Enter key:
        # In result table: opens/executes selected file
        # On buttons: triggers button click
        if key in (Qt.Key_Return, Qt.Key_Enter):
            return True

        # Space key on QPushButton (triggers button click)
        if key == Qt.Key_Space and isinstance(watched, QPushButton):
            return True

        return False

    def eventFilter(self, watched, event):
        """
        Global event filter: If the pressed key is not a shortcut or navigation command,
        automatically focus the search input and type the character or perform Backspace/Paste.
        """
        if event.type() == QEvent.KeyPress:
            # 0. Global application filter intercepts all QObjects (including QWindow).
            # We only process QWidget events here.
            if not isinstance(watched, QWidget):
                return super().eventFilter(watched, event)

            # 1. If target is already the search input line edit, let Qt handle natively
            if watched is self.search_bar.input:
                return False

            # 2. Only intercept when MainWindow is visible and not minimized
            if not self.isVisible() or self.isMinimized():
                return False

            # 3. Only intercept if event belongs to this window (ignore child dialogs like TagDialog or QMessageBox)
            if watched.window() is not self:
                return False

            key = event.key()
            modifiers = event.modifiers()

            # 4. If focus is within the tag sidebar: Up/Down switch between tags
            is_in_sidebar = bool(self.sidebar.isAncestorOf(watched) or watched is self.sidebar)
            if is_in_sidebar and not (modifiers & (Qt.ControlModifier | Qt.AltModifier)):
                if key == Qt.Key_Down:
                    self.sidebar.select_next_tag(set_focus=True)
                    return True
                elif key == Qt.Key_Up:
                    self.sidebar.select_prev_tag(set_focus=True)
                    return True
                elif key == Qt.Key_Right:
                    self.result_table.select_first_row()
                    return True

            # 5. Check if this key is a registered shortcut or navigation command
            if self._is_shortcut_or_navigation_key(event, watched):
                return False

            # 6. Check if key is a printable character, Backspace, or Ctrl+V
            text = event.text()
            is_backspace = (key == Qt.Key_Backspace)
            is_paste = bool(modifiers == Qt.ControlModifier and key == Qt.Key_V)
            is_printable = bool(text and text.isprintable())

            if is_printable or is_backspace or is_paste:
                self.search_bar.focus_and_append()
                QApplication.sendEvent(self.search_bar.input, event)
                return True

        return super().eventFilter(watched, event)

    def toggle_sidebar(self):
        """Toggles sidebar visibility between expanded and collapsed."""
        is_visible = self.sidebar.isVisible()
        self.sidebar.setVisible(not is_visible)
        self.expand_sidebar_btn.setVisible(is_visible)
        self.config.set_sidebar_collapsed(is_visible)

    def _init_global_hotkey(self):
        """Registers the global hotkey (e.g. Ctrl+Shift+F)."""
        hwnd = int(self.winId())
        self.hotkey_mgr = GlobalHotkeyManager(hwnd)
        hk = self.config.hotkey
        ok = self.hotkey_mgr.register(HOTKEY_ID_MAIN, hk)
        if ok:
            logger.info(f"Registered global hotkey '{hk}' successfully on HWND {hwnd}")
        else:
            logger.warning(f"Could not register global hotkey '{hk}' on HWND {hwnd}")

    def showEvent(self, event):
        super().showEvent(event)
        if self.hotkey_mgr is None:
            self._init_global_hotkey()

    def nativeEvent(self, event_type, message):
        """Catches WM_HOTKEY from Win32 message loop to summon window from anywhere."""
        if event_type in (b"windows_generic_MSG", "windows_generic_MSG"):
            msg = wintypes.MSG.from_address(int(message))
            if msg.message == win32con.WM_HOTKEY:
                if msg.wParam == HOTKEY_ID_MAIN:
                    logger.debug("Received WM_HOTKEY, activating window.")
                    self.activate_and_show()
                    return True, 0
        return super().nativeEvent(event_type, message)

    def activate_and_show(self):
        """Brings the window to the front, restores from tray, and focuses search input."""
        logger.debug("activate_and_show called")
        if self.isMinimized() or not self.isVisible():
            self.show()
            self.setWindowState(self.windowState() & ~Qt.WindowMinimized | Qt.WindowActive)

        self.raise_()
        self.activateWindow()

        hwnd = int(self.winId())
        user32.ShowWindow(hwnd, SW_RESTORE)
        user32.SetForegroundWindow(hwnd)

        self.search_bar.set_focus()

    def hide_to_tray(self):
        """Hides the window to Windows notification area."""
        logger.debug("hide_to_tray called")
        self.hide()
        if not self._first_minimize_tip_shown:
            self._first_minimize_tip_shown = True
            hk = self.config.hotkey
            self.tray_icon.showMessage(
                "Everything快搜已在后台常驻",
                f"可随时按下全局热键 {hk} 或双击托盘图标呼出主界面。",
                QSystemTrayIcon.Information,
                2500
            )

    def closeEvent(self, event):
        """Minimize to tray instead of exiting on window X close."""
        self.hide_to_tray()
        event.ignore()

    def _on_request_exit(self):
        """Prompts for confirmation before shutting down completely."""
        reply = QMessageBox.question(
            self,
            "退出程序",
            "确定要完全退出 Everything快搜 吗？\n\n（退出后全局热键及后台常驻将关闭）",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )
        if reply == QMessageBox.Yes:
            self.force_exit()

    def force_exit(self):
        """Exits the application cleanly."""
        logger.info("force_exit requested, shutting down application.")
        self._save_window_state()
        if self._active_worker:
            self._active_worker.abort()
        if self.hotkey_mgr:
            self.hotkey_mgr.unregister_all()
        app_inst = QApplication.instance()
        if app_inst:
            app_inst.removeEventFilter(self)
        self.tray_icon.hide()
        QApplication.quit()

    def _on_tray_activated(self, reason):
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            if self.isVisible() and not self.isMinimized() and self.isActiveWindow():
                self.hide_to_tray()
            else:
                self.activate_and_show()

    def _restore_window_state(self):
        win_cfg = self.config.window_config
        w = win_cfg.get("width", 1000)
        h = win_cfg.get("height", 650)
        self.resize(w, h)

        # Restore sidebar collapse state
        if self.config.is_sidebar_collapsed:
            self.sidebar.hide()
            self.expand_sidebar_btn.show()
        else:
            self.sidebar.show()
            self.expand_sidebar_btn.hide()

        if win_cfg.get("remember_position", True):
            x = win_cfg.get("x", -1)
            y = win_cfg.get("y", -1)
            if x >= 0 and y >= 0:
                self.move(x, y)
                return

        screen = QApplication.primaryScreen()
        if screen:
            geom = screen.availableGeometry()
            self.move((geom.width() - w) // 2, (geom.height() - h) // 2)

    def _save_window_state(self):
        pos = self.pos()
        size = self.size()
        self.config.update_window_geometry(pos.x(), pos.y(), size.width(), size.height())

    def refresh_search(self):
        """
        Launches an asynchronous background search worker.
        GUI remains completely fluid and responsive.
        """
        tag = self.tag_bar.get_active_tag()
        if not tag:
            self.result_table.set_results([])
            self.status_text.setText("未选择有效标签")
            return

        tag_name = tag.get("name", "未命名")
        tag_path = tag.get("path", "")
        extensions = tag.get("extensions", "*.*")
        default_sort = tag.get("default_sort", "modified_desc")
        keyword = self.search_bar.get_text()

        # Update status immediately
        self.status_text.setText(f"🔍 正在检索 [{tag_name}] ...")

        # Increment request ID
        self._current_request_id += 1
        req_id = self._current_request_id

        # Cancel previous worker if still running
        if self._active_worker and self._active_worker.isRunning():
            self._active_worker.abort()

        # Start new worker
        worker = SearchWorker(
            client=self.client,
            tag_path=tag_path,
            extensions=extensions,
            keyword=keyword,
            sort_mode=default_sort,
            request_id=req_id,
            parent=self
        )
        worker.search_finished.connect(self._on_search_finished)
        worker.search_failed.connect(self._on_search_failed)
        self._active_worker = worker
        worker.start()

    def _on_search_finished(self, results: List[EverythingResult], elapsed_ms: float, engine_name: str, request_id: int):
        # Ignore stale requests
        if request_id != self._current_request_id:
            logger.debug(f"Ignoring stale search result for request #{request_id} (current #{self._current_request_id})")
            return

        tag = self.tag_bar.get_active_tag()
        tag_name = tag.get("name", "未命名") if tag else ""
        extensions = tag.get("extensions", "") if tag else ""

        self.result_table.set_results(results)
        count = len(results)
        self.status_text.setText(
            f"共找到 {count} 项 (耗时 {elapsed_ms:.1f} ms) | 标签: [{tag_name}] {extensions} | 引擎: {engine_name}"
        )

    def _on_search_failed(self, error_msg: str, request_id: int):
        if request_id != self._current_request_id:
            return
        self.status_text.setText(f"❌ 检索失败: {error_msg}")

    def _on_tag_selected(self, tag_data: Dict[str, Any]):
        logger.info(f"Tag switched to: {tag_data.get('name')} (path: {tag_data.get('path')})")
        self.refresh_search()

    def _on_search_changed(self, text: str):
        self.refresh_search()

    def _on_search_return_pressed(self):
        """Directly opens/executes the first search result when Enter is pressed in search bar."""
        logger.debug("Search bar Return pressed, opening first result item.")
        self.result_table.open_first_item()

    def _on_search_ctrl_return_pressed(self):
        """Directly locates the first search result in Explorer when Ctrl+Enter is pressed in search bar."""
        logger.debug("Search bar Ctrl+Return pressed, locating first result in Explorer.")
        self.result_table.locate_first_item_in_explorer()

    def _on_add_tag(self):
        dialog = TagDialog(parent=self)
        if dialog.exec():
            data = dialog.get_data()
            new_tag = self.config.add_tag(
                name=data["name"],
                path=data["path"],
                extensions=data["extensions"],
                default_sort=data["default_sort"]
            )
            logger.info(f"Added new tag: {new_tag}")
            self.tag_bar.set_tags(self.config.tags, active_tag_id=new_tag["id"])
            self.refresh_search()

    def _on_edit_tag(self, tag_data: Dict[str, Any]):
        dialog = TagDialog(tag_data=tag_data, parent=self)
        if dialog.exec():
            data = dialog.get_data()
            tag_id = tag_data.get("id")
            self.config.update_tag(
                tag_id=tag_id,
                name=data["name"],
                path=data["path"],
                extensions=data["extensions"],
                default_sort=data["default_sort"]
            )
            logger.info(f"Updated tag {tag_id}: {data}")
            self.tag_bar.set_tags(self.config.tags, active_tag_id=tag_id)
            self.refresh_search()

    def _on_delete_tag(self, tag_data: Dict[str, Any]):
        name = tag_data.get("name", "")
        reply = QMessageBox.question(
            self,
            "确认删除",
            f"确定要删除标签「{name}」吗？",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )
        if reply == QMessageBox.Yes:
            tag_id = tag_data.get("id")
            self.config.delete_tag(tag_id)
            logger.info(f"Deleted tag {tag_id} ({name})")
            curr = self.tag_bar.get_active_tag()
            curr_id = curr.get("id") if curr else None
            self.tag_bar.set_tags(self.config.tags, active_tag_id=curr_id)
            self.refresh_search()

    def _on_clone_tag(self, tag_data: Dict[str, Any]):
        """Duplicates the given tag as a new preset tag."""
        base_name = tag_data.get("name", "未命名")
        new_name = f"{base_name} - 副本"
        new_tag = self.config.add_tag(
            name=new_name,
            path=tag_data.get("path", ""),
            extensions=tag_data.get("extensions", "*.*"),
            default_sort=tag_data.get("default_sort", "modified_desc")
        )
        logger.info(f"Cloned tag {tag_data.get('id')} to new tag: {new_tag}")
        self.tag_bar.set_tags(self.config.tags, active_tag_id=new_tag["id"])
        self.refresh_search()
        self.status_text.setText(f"已复制并创建新标签: [{new_name}]")

    def _on_tags_reordered(self, new_tags: List[Dict[str, Any]]):
        """Persists drag-and-drop tag reordering into config and normalizes shortcuts."""
        self.config.reorder_tags(new_tags)
        curr = self.tag_bar.get_active_tag()
        curr_id = curr.get("id") if curr else None
        self.tag_bar.set_tags(self.config.tags, active_tag_id=curr_id)
        logger.info("Tags order updated and shortcuts normalized.")
        self.status_text.setText("标签排序已更新")

    def _reload_config(self):
        self.config.load()
        self.tag_bar.set_tags(self.config.tags)
        self.refresh_search()
        self.status_text.setText("已重新载入配置文件 config.json")
        logger.info("Configuration reloaded from config.json")

    def _show_about(self):
        log_path = get_log_file_path()
        QMessageBox.about(
            self,
            "关于 Everything快搜",
            "<b>Everything快搜</b><br><br>"
            "基于 Voidtools Everything IPC 与 Windows Shell 深度集成的轻量高效文件快搜工具。<br><br>"
            "特性：<br>"
            "• 多路径、多后缀胶囊标签快速切换 (Alt+1 ~ Alt+9)<br>"
            "• 支持拖拽标签自由排序、右键一键复制标签<br>"
            "• 全异步高并发检索，界面永不卡死<br>"
            "• Windows 原生资源管理器右键菜单无缝挂载<br>"
            "• 系统托盘常驻与全局热键一键置顶呼出 (Ctrl+Shift+F)<br><br>"
            f"运行日志: {log_path}<br>"
            "版本: 1.0.0 (Portable)"
        )
