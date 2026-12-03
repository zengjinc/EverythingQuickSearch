from PySide6.QtCore import Qt, Signal, QTimer, QEvent
from PySide6.QtWidgets import (
    QWidget, QHBoxLayout, QLineEdit, QPushButton, QLabel
)


class SearchBar(QWidget):
    """Modern search bar with debounce timer, clear button, and key navigation."""

    search_text_changed = Signal(str)
    return_pressed = Signal()
    ctrl_return_pressed = Signal()
    down_arrow_pressed = Signal()
    escape_pressed = Signal()

    def __init__(self, debounce_ms: int = 120, parent=None):
        super().__init__(parent)
        self.debounce_ms = debounce_ms

        self._debounce_timer = QTimer(self)
        self._debounce_timer.setSingleShot(True)
        self._debounce_timer.timeout.connect(self._on_timer_timeout)

        self._setup_ui()

    def _setup_ui(self):
        container_layout = QHBoxLayout(self)
        container_layout.setContentsMargins(0, 0, 0, 8)
        container_layout.setSpacing(0)

        self.box = QWidget(self)
        self.box.setObjectName("SearchBarContainer")
        box_layout = QHBoxLayout(self.box)
        box_layout.setContentsMargins(8, 2, 8, 2)
        box_layout.setSpacing(6)

        # Search icon label
        self.icon_label = QLabel("🔍", self.box)
        self.icon_label.setStyleSheet("color: #64748b; font-size: 14px; background: transparent;")
        box_layout.addWidget(self.icon_label, 0)

        # Search line edit
        self.input = QLineEdit(self.box)
        self.input.setObjectName("SearchInput")
        self.input.setPlaceholderText("输入关键字或 Everything 原生检索语法 (如: battle *.lua | size:>10mb)...")
        self.input.textChanged.connect(self._on_text_changed)
        self.input.installEventFilter(self)
        box_layout.addWidget(self.input, 1)

        # Clear button
        self.clear_btn = QPushButton("✕", self.box)
        self.clear_btn.setObjectName("ClearSearchBtn")
        self.clear_btn.setCursor(Qt.PointingHandCursor)
        self.clear_btn.setToolTip("清空搜索内容 (Esc)")
        self.clear_btn.setFixedSize(22, 22)
        self.clear_btn.clicked.connect(self.clear)
        self.clear_btn.setVisible(False)
        box_layout.addWidget(self.clear_btn, 0)

        container_layout.addWidget(self.box)

    def _on_text_changed(self, text: str):
        self.clear_btn.setVisible(bool(text))
        self._debounce_timer.start(self.debounce_ms)

    def _on_timer_timeout(self):
        self.search_text_changed.emit(self.input.text())

    def eventFilter(self, watched, event):
        if watched == self.input and event.type() == QEvent.KeyPress:
            key = event.key()
            modifiers = event.modifiers()
            if key in (Qt.Key_Return, Qt.Key_Enter):
                # Flush pending debounce query immediately
                if self._debounce_timer.isActive():
                    self._debounce_timer.stop()
                    self._on_timer_timeout()
                if modifiers & Qt.ControlModifier:
                    self.ctrl_return_pressed.emit()
                else:
                    self.return_pressed.emit()
                return True
            elif key == Qt.Key_Down and not (modifiers & (Qt.ControlModifier | Qt.AltModifier)):
                self.down_arrow_pressed.emit()
                return True
            elif key == Qt.Key_Escape:
                if self.input.text():
                    self.clear()
                else:
                    self.escape_pressed.emit()
                return True
        return super().eventFilter(watched, event)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Down:
            self.down_arrow_pressed.emit()
            event.accept()
        elif event.key() == Qt.Key_Escape:
            if self.input.text():
                self.clear()
            else:
                self.escape_pressed.emit()
            event.accept()
        else:
            super().keyPressEvent(event)

    def get_text(self) -> str:
        return self.input.text().strip()

    def set_text(self, text: str):
        self.input.setText(text)

    def clear(self):
        self.input.clear()
        self.input.setFocus()
        self.search_text_changed.emit("")

    def set_focus(self):
        self.input.setFocus()
        self.input.selectAll()

    def focus_and_append(self):
        """Focuses the input and moves cursor to the end without selecting all text."""
        self.input.setFocus()
        self.input.setCursorPosition(len(self.input.text()))
