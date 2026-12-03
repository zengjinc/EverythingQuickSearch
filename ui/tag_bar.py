import os
import subprocess
from typing import List, Dict, Any, Optional
from PySide6.QtCore import Qt, Signal, QEvent, QMimeData, QPoint
from PySide6.QtGui import QDrag, QPixmap
from PySide6.QtWidgets import (
    QWidget, QHBoxLayout, QVBoxLayout, QPushButton, QScrollArea, QMenu,
    QMessageBox, QApplication, QLabel, QFrame
)

MIME_TAG_REORDER = "application/x-quicksearch-tag-id"


class SidebarTagItem(QPushButton):
    """Vertical list item representing a tag in the sidebar with context menu and hover delete."""

    tag_clicked = Signal(dict)
    tag_edit_requested = Signal(dict)
    tag_clone_requested = Signal(dict)
    tag_delete_requested = Signal(dict)
    tag_reorder_requested = Signal(str, str, bool)  # src_id, target_id, after

    def __init__(self, tag_data: Dict[str, Any], is_active: bool = False, parent=None):
        super().__init__(parent)
        self.tag_data = tag_data
        self.is_active = is_active
        self._drag_start_pos: Optional[QPoint] = None
        self.setAcceptDrops(True)

        self.setObjectName("SidebarTagItem")
        self.setProperty("class", "sidebar-tag-item")
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(34)
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self._show_context_menu)
        self.clicked.connect(lambda: self.tag_clicked.emit(self.tag_data))

        # Close 'x' button shown on hover at right edge
        self.close_btn = QPushButton("✕", self)
        self.close_btn.setObjectName("TagCloseBtn")
        self.close_btn.setFixedSize(16, 16)
        self.close_btn.setCursor(Qt.PointingHandCursor)
        self.close_btn.setToolTip("删除标签")
        self.close_btn.hide()
        self.close_btn.clicked.connect(self._on_close_clicked)
        self.close_btn.installEventFilter(self)

        self.update_appearance(is_active)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.close_btn.move(self.width() - 24, (self.height() - 16) // 2)

    def enterEvent(self, event):
        self.close_btn.show()
        super().enterEvent(event)

    def leaveEvent(self, event):
        pos = self.mapFromGlobal(self.cursor().pos())
        if not self.rect().contains(pos):
            self.close_btn.hide()
        super().leaveEvent(event)

    def eventFilter(self, watched, event):
        if watched == self.close_btn and event.type() == QEvent.Leave:
            pos = self.mapFromGlobal(self.cursor().pos())
            if not self.rect().contains(pos):
                self.close_btn.hide()
        return super().eventFilter(watched, event)

    def _on_close_clicked(self):
        self.tag_delete_requested.emit(self.tag_data)

    def update_appearance(self, is_active: bool):
        self.is_active = is_active
        self.setProperty("active", "true" if is_active else "false")
        name = self.tag_data.get("name", "未命名")
        self.setText(f"📁  {name}")

        path = self.tag_data.get("path", "")
        exts = self.tag_data.get("extensions", "*.*")
        shortcut = self.tag_data.get("shortcut", "")
        sc_hint = f" ({shortcut})" if shortcut else ""
        self.setToolTip(f"名称: {name}{sc_hint}\n路径: {path}\n后缀: {exts}\n提示: 拖拽可调整排序，右键菜单更多操作")

        self.style().unpolish(self)
        self.style().polish(self)

    def keyPressEvent(self, event):
        key = event.key()
        modifiers = event.modifiers()
        if not (modifiers & (Qt.ControlModifier | Qt.AltModifier)):
            sidebar = self.window().findChild(TagSidebar) if self.window() else None
            if sidebar:
                if key == Qt.Key_Down:
                    sidebar.select_next_tag(set_focus=True)
                    event.accept()
                    return
                elif key == Qt.Key_Up:
                    sidebar.select_prev_tag(set_focus=True)
                    event.accept()
                    return
                elif key == Qt.Key_Right:
                    sidebar.right_arrow_pressed.emit()
                    event.accept()
                    return
        super().keyPressEvent(event)

    def focusInEvent(self, event):
        super().focusInEvent(event)
        self.style().unpolish(self)
        self.style().polish(self)

    def focusOutEvent(self, event):
        super().focusOutEvent(event)
        self.style().unpolish(self)
        self.style().polish(self)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._drag_start_pos = event.pos()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if event.buttons() & Qt.LeftButton and self._drag_start_pos is not None:
            dist = (event.pos() - self._drag_start_pos).manhattanLength()
            if dist > QApplication.startDragDistance():
                self.setDown(False)
                drag = QDrag(self)
                mime = QMimeData()
                tag_id = self.tag_data.get("id", "")
                mime.setData(MIME_TAG_REORDER, tag_id.encode("utf-8"))
                drag.setMimeData(mime)

                pix = self.grab()
                drag.setPixmap(pix)
                drag.setHotSpot(event.pos())

                drag.exec(Qt.MoveAction)
                self._drag_start_pos = None
                return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._drag_start_pos = None
        super().mouseReleaseEvent(event)

    def dragEnterEvent(self, event):
        if event.mimeData().hasFormat(MIME_TAG_REORDER):
            src_id = bytes(event.mimeData().data(MIME_TAG_REORDER)).decode("utf-8")
            if src_id != self.tag_data.get("id"):
                event.acceptProposedAction()
                return
        event.ignore()

    def dragMoveEvent(self, event):
        if event.mimeData().hasFormat(MIME_TAG_REORDER):
            event.acceptProposedAction()
            return
        event.ignore()

    def dropEvent(self, event):
        if event.mimeData().hasFormat(MIME_TAG_REORDER):
            src_id = bytes(event.mimeData().data(MIME_TAG_REORDER)).decode("utf-8")
            target_id = self.tag_data.get("id")
            if src_id != target_id:
                # Vertical check: top half -> before, bottom half -> after
                after = (event.pos().y() > self.height() / 2)
                self.tag_reorder_requested.emit(src_id, target_id, after)
                event.acceptProposedAction()
                return
        event.ignore()

    def _show_context_menu(self, pos):
        menu = QMenu(self)
        action_edit = menu.addAction("✏️  编辑标签...")
        action_clone = menu.addAction("📑  复制标签")
        action_copy = menu.addAction("📋  复制文件夹路径")
        action_open = menu.addAction("📂  在资源管理器中打开")
        menu.addSeparator()
        action_delete = menu.addAction("🗑️  删除标签")

        chosen = menu.exec(self.mapToGlobal(pos))
        path = self.tag_data.get("path", "")

        if chosen == action_edit:
            self.tag_edit_requested.emit(self.tag_data)
        elif chosen == action_clone:
            self.tag_clone_requested.emit(self.tag_data)
        elif chosen == action_copy:
            if path:
                QApplication.clipboard().setText(path)
        elif chosen == action_open:
            if path and os.path.exists(path):
                subprocess.Popen(f'explorer.exe "{os.path.normpath(path)}"', shell=True)
        elif chosen == action_delete:
            self.tag_delete_requested.emit(self.tag_data)


# Backwards compatibility alias
TagCapsuleButton = SidebarTagItem


class TagSidebar(QWidget):
    """Vertical sidebar for browsing, sorting, adding, and managing tags."""

    tag_selected = Signal(dict)
    tag_edit_requested = Signal(dict)
    tag_clone_requested = Signal(dict)
    tag_delete_requested = Signal(dict)
    tags_reordered = Signal(list)
    add_tag_requested = Signal()
    collapse_requested = Signal()
    exit_app_requested = Signal()
    right_arrow_pressed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._tags: List[Dict[str, Any]] = []
        self._active_tag_id: Optional[str] = None
        self._buttons: List[SidebarTagItem] = []

        self.setObjectName("SidebarWidget")
        self.setFixedWidth(200)

        self._setup_ui()

    def _setup_ui(self):
        sidebar_layout = QVBoxLayout(self)
        sidebar_layout.setContentsMargins(10, 14, 10, 10)
        sidebar_layout.setSpacing(8)

        # Header: Title + Add Button + Collapse Button
        header_layout = QHBoxLayout()
        header_layout.setContentsMargins(2, 0, 2, 0)
        header_layout.setSpacing(4)

        title_label = QLabel("🏷️ 快捷标签", self)
        title_label.setObjectName("SidebarTitle")

        self.add_btn = QPushButton("+", self)
        self.add_btn.setObjectName("SidebarAddBtn")
        self.add_btn.setToolTip("添加新标签")
        self.add_btn.setFixedSize(26, 26)
        self.add_btn.setCursor(Qt.PointingHandCursor)
        self.add_btn.clicked.connect(self.add_tag_requested.emit)

        self.collapse_btn = QPushButton("◀", self)
        self.collapse_btn.setObjectName("SidebarCollapseBtn")
        self.collapse_btn.setToolTip("折叠侧边栏 (Ctrl+B)")
        self.collapse_btn.setFixedSize(26, 26)
        self.collapse_btn.setCursor(Qt.PointingHandCursor)
        self.collapse_btn.clicked.connect(self.collapse_requested.emit)

        header_layout.addWidget(title_label)
        header_layout.addStretch(1)
        header_layout.addWidget(self.add_btn)
        header_layout.addWidget(self.collapse_btn)
        sidebar_layout.addLayout(header_layout)

        # Vertical Scroll Area for tags
        self.scroll_area = QScrollArea(self)
        self.scroll_area.setObjectName("SidebarScrollArea")
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)

        self.container = QWidget()
        self.container.setObjectName("SidebarContainer")
        self.tag_layout = QVBoxLayout(self.container)
        self.tag_layout.setContentsMargins(0, 4, 0, 4)
        self.tag_layout.setSpacing(4)
        self.tag_layout.setAlignment(Qt.AlignTop)

        self.scroll_area.setWidget(self.container)
        sidebar_layout.addWidget(self.scroll_area, 1)

    def set_tags(self, tags: List[Dict[str, Any]], active_tag_id: Optional[str] = None):
        """Rebuilds sidebar items with the provided list of tags."""
        self._tags = list(tags)
        if active_tag_id:
            self._active_tag_id = active_tag_id
        elif tags and not self._active_tag_id:
            self._active_tag_id = tags[0].get("id")

        # Clear existing buttons
        while self.tag_layout.count():
            item = self.tag_layout.takeAt(0)
            widget = item.widget()
            if widget:
                widget.setParent(None)
                widget.deleteLater()
        self._buttons.clear()

        # Add new items
        for tag in self._tags:
            is_active = (tag.get("id") == self._active_tag_id)
            btn = SidebarTagItem(tag, is_active=is_active, parent=self.container)
            btn.tag_clicked.connect(self._on_button_clicked)
            btn.tag_edit_requested.connect(self.tag_edit_requested.emit)
            btn.tag_clone_requested.connect(self.tag_clone_requested.emit)
            btn.tag_delete_requested.connect(self.tag_delete_requested.emit)
            btn.tag_reorder_requested.connect(self._on_item_reorder)
            self.tag_layout.addWidget(btn)
            self._buttons.append(btn)

    def _on_item_reorder(self, src_id: str, target_id: str, after: bool):
        src_idx = -1
        target_idx = -1
        for idx, tag in enumerate(self._tags):
            if tag.get("id") == src_id:
                src_idx = idx
            elif tag.get("id") == target_id:
                target_idx = idx

        if src_idx >= 0 and target_idx >= 0:
            tag_item = self._tags.pop(src_idx)
            new_target_idx = -1
            for idx, tag in enumerate(self._tags):
                if tag.get("id") == target_id:
                    new_target_idx = idx
                    break
            insert_pos = new_target_idx + 1 if after else new_target_idx
            self._tags.insert(insert_pos, tag_item)
            self.tags_reordered.emit(list(self._tags))

    _on_capsule_reorder = _on_item_reorder

    def _on_button_clicked(self, tag_data: Dict[str, Any]):
        tag_id = tag_data.get("id")
        self.set_active_tag_id(tag_id)
        self.tag_selected.emit(tag_data)

    def set_active_tag_id(self, tag_id: str):
        self._active_tag_id = tag_id
        for btn in self._buttons:
            is_active = (btn.tag_data.get("id") == tag_id)
            btn.update_appearance(is_active)

    def get_active_tag(self) -> Optional[Dict[str, Any]]:
        for tag in self._tags:
            if tag.get("id") == self._active_tag_id:
                return tag
        if self._tags:
            return self._tags[0]
        return None

    def get_active_index(self) -> int:
        """Returns the 0-based index of the currently active tag."""
        for idx, tag in enumerate(self._tags):
            if tag.get("id") == self._active_tag_id:
                return idx
        return 0

    def select_tag_by_index(self, index: int, set_focus: bool = False) -> bool:
        """Selects a tag by 0-based index, updates appearance, scrolls into view and optionally focuses."""
        if not self._tags:
            return False
        if 0 <= index < len(self._tags):
            tag = self._tags[index]
            self.set_active_tag_id(tag.get("id"))
            self.tag_selected.emit(tag)
            if 0 <= index < len(self._buttons):
                btn = self._buttons[index]
                self.scroll_area.ensureWidgetVisible(btn, 0, 12)
                if set_focus:
                    btn.setFocus()
            return True
        return False

    def select_next_tag(self, set_focus: bool = False) -> bool:
        """Switches to the next tag with wrap-around."""
        if not self._tags:
            return False
        curr_idx = self.get_active_index()
        next_idx = (curr_idx + 1) % len(self._tags)
        return self.select_tag_by_index(next_idx, set_focus=set_focus)

    def select_prev_tag(self, set_focus: bool = False) -> bool:
        """Switches to the previous tag with wrap-around."""
        if not self._tags:
            return False
        curr_idx = self.get_active_index()
        prev_idx = (curr_idx - 1 + len(self._tags)) % len(self._tags)
        return self.select_tag_by_index(prev_idx, set_focus=set_focus)

    def focus_active_tag(self):
        """Sets focus to the currently active tag button and ensures it is visible."""
        curr_idx = self.get_active_index()
        if 0 <= curr_idx < len(self._buttons):
            btn = self._buttons[curr_idx]
            self.scroll_area.ensureWidgetVisible(btn, 0, 12)
            btn.setFocus()


# Backwards compatibility alias
TagBar = TagSidebar
