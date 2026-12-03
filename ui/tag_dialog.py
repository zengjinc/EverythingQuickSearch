import os
from typing import Dict, Any, Optional
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QLineEdit,
    QPushButton, QFileDialog, QComboBox, QMessageBox, QFrame, QWidget
)


class TagDialog(QDialog):
    """
    Spacious, clean dialog for creating and editing path/extension preset tags.
    DPI-aware with ample breathing room to prevent any content clipping.
    """

    PRESETS = [
        ("📜 脚本 (lua / py / bat)", "*.lua;*.py;*.bat;*.sh;*.cs"),
        ("🎨 美术 (png / jpg / psd)", "*.png;*.jpg;*.tga;*.psd;*.bmp;*.webp"),
        ("⚙️ 配置 (json / xml / csv)", "*.json;*.xml;*.csv;*.kv;*.ini;*.yaml"),
        ("📝 文档 (doc / pdf / txt)", "*.md;*.txt;*.docx;*.pdf;*.xlsx"),
        ("🎵 音频 (wav / mp3 / ogg)", "*.wav;*.mp3;*.ogg;*.flac"),
        ("📁 全部 (*.* 所有格式)", "*.*"),
    ]

    SORT_OPTIONS = [
        ("修改时间 降序 (最新文件排在最前)", "modified_desc"),
        ("修改时间 升序 (最旧文件排在最前)", "modified_asc"),
        ("文件名称 升序 (A -> Z)", "name_asc"),
        ("文件名称 降序 (Z -> A)", "name_desc"),
        ("文件大小 降序 (大文件排在最前)", "size_desc"),
        ("文件大小 升序 (小文件排在最前)", "size_asc"),
    ]

    def __init__(self, tag_data: Optional[Dict[str, Any]] = None, parent=None):
        super().__init__(parent)
        self.tag_data = tag_data or {}
        self.is_edit = bool(tag_data)

        self.setWindowTitle("编辑标签" if self.is_edit else "添加新标签")
        # Generous dimensions to prevent any clipping on high-DPI screens
        self.resize(680, 530)
        self.setMinimumSize(640, 500)
        self.setModal(True)

        self._setup_ui()
        self._load_data()

    def _setup_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(28, 22, 28, 22)
        main_layout.setSpacing(14)

        # 1. Tag Name Section
        name_label = QLabel("标签名称:", self)
        name_label.setStyleSheet("font-weight: 600; font-size: 13px; color: #0f172a;")
        self.name_input = QLineEdit(self)
        self.name_input.setPlaceholderText("例如: 游戏脚本 / UI图片 / 数据配置")
        self.name_input.setMinimumHeight(38)
        main_layout.addWidget(name_label)
        main_layout.addWidget(self.name_input)

        # 2. Folder Path Section
        path_label = QLabel("目标文件夹路径:", self)
        path_label.setStyleSheet("font-weight: 600; font-size: 13px; color: #0f172a;")
        path_layout = QHBoxLayout()
        path_layout.setSpacing(10)

        self.path_input = QLineEdit(self)
        self.path_input.setPlaceholderText("例如: D:\\Projects\\Game\\scripts")
        self.path_input.setMinimumHeight(38)

        self.browse_btn = QPushButton("📂 浏览文件夹...", self)
        self.browse_btn.setProperty("class", "secondary-btn")
        self.browse_btn.setCursor(Qt.PointingHandCursor)
        self.browse_btn.setMinimumHeight(38)
        self.browse_btn.clicked.connect(self._browse_folder)

        path_layout.addWidget(self.path_input, 1)
        path_layout.addWidget(self.browse_btn, 0)

        main_layout.addWidget(path_label)
        main_layout.addLayout(path_layout)

        # 3. File Extensions Section
        ext_label = QLabel("文件扩展名过滤规则:", self)
        ext_label.setStyleSheet("font-weight: 600; font-size: 13px; color: #0f172a;")
        self.ext_input = QLineEdit(self)
        self.ext_input.setPlaceholderText("例如: *.lua;*.py 或 png|jpg|tga (*.* 表示不过滤)")
        self.ext_input.setMinimumHeight(38)
        main_layout.addWidget(ext_label)
        main_layout.addWidget(self.ext_input)

        # Quick Preset Buttons in 2 rows x 3 columns grid
        preset_hint = QLabel("常用预设 (点击可一键填入上方过滤规则):", self)
        preset_hint.setStyleSheet("font-size: 12px; color: #64748b; font-weight: 500; margin-top: 2px;")
        main_layout.addWidget(preset_hint)

        preset_grid = QGridLayout()
        preset_grid.setHorizontalSpacing(10)
        preset_grid.setVerticalSpacing(8)

        for idx, (label_text, pattern) in enumerate(self.PRESETS):
            row = idx // 3
            col = idx % 3
            pill_btn = QPushButton(label_text, self)
            pill_btn.setProperty("class", "preset-pill")
            pill_btn.setCursor(Qt.PointingHandCursor)
            pill_btn.setToolTip(f"点击一键填入规则：{pattern}")
            pill_btn.setMinimumHeight(34)
            pill_btn.clicked.connect(lambda checked=False, p=pattern: self.ext_input.setText(p))
            preset_grid.addWidget(pill_btn, row, col)

        main_layout.addLayout(preset_grid)

        # 4. Default Sort Combo Section
        sort_layout = QHBoxLayout()
        sort_layout.setSpacing(12)

        sort_label = QLabel("默认排序方式:", self)
        sort_label.setStyleSheet("font-weight: 600; font-size: 13px; color: #0f172a;")

        self.sort_combo = QComboBox(self)
        self.sort_combo.setMinimumHeight(38)
        for label, val in self.SORT_OPTIONS:
            self.sort_combo.addItem(label, val)

        sort_layout.addWidget(sort_label, 0)
        sort_layout.addWidget(self.sort_combo, 1)
        main_layout.addLayout(sort_layout)

        main_layout.addStretch(1)

        # Subtle Divider Line
        divider = QFrame(self)
        divider.setFrameShape(QFrame.HLine)
        divider.setStyleSheet("background-color: #e2e8f0; max-height: 1px;")
        main_layout.addWidget(divider)

        # Action Buttons
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(12)
        btn_layout.setAlignment(Qt.AlignRight)

        self.cancel_btn = QPushButton("取消", self)
        self.cancel_btn.setProperty("class", "secondary-btn")
        self.cancel_btn.setCursor(Qt.PointingHandCursor)
        self.cancel_btn.setMinimumHeight(38)
        self.cancel_btn.clicked.connect(self.reject)

        self.save_btn = QPushButton("保存标签", self)
        self.save_btn.setProperty("class", "primary-btn")
        self.save_btn.setCursor(Qt.PointingHandCursor)
        self.save_btn.setMinimumHeight(38)
        self.save_btn.clicked.connect(self._validate_and_save)

        btn_layout.addWidget(self.cancel_btn)
        btn_layout.addWidget(self.save_btn)
        main_layout.addLayout(btn_layout)

    def _load_data(self):
        if self.is_edit:
            self.name_input.setText(self.tag_data.get("name", ""))
            self.path_input.setText(self.tag_data.get("path", ""))
            self.ext_input.setText(self.tag_data.get("extensions", "*.*"))
            sort_val = self.tag_data.get("default_sort", "modified_desc")
            for idx, (_, val) in enumerate(self.SORT_OPTIONS):
                if val == sort_val:
                    self.sort_combo.setCurrentIndex(idx)
                    break
        else:
            self.ext_input.setText("*.lua;*.py;*.bat")

    def _browse_folder(self):
        curr = self.path_input.text().strip() or os.getcwd()
        folder = QFileDialog.getExistingDirectory(self, "选择目标文件夹", curr)
        if folder:
            self.path_input.setText(os.path.normpath(folder))

    def _validate_and_save(self):
        name = self.name_input.text().strip()
        path = self.path_input.text().strip()
        exts = self.ext_input.text().strip() or "*.*"
        sort_val = self.sort_combo.currentData()

        if not name:
            QMessageBox.warning(self, "提示", "请输入标签名称！")
            self.name_input.setFocus()
            return

        if not path:
            QMessageBox.warning(self, "提示", "请输入目标文件夹路径！")
            self.path_input.setFocus()
            return

        if not os.path.exists(path):
            reply = QMessageBox.question(
                self,
                "路径不存在",
                f"指定的文件夹路径目前不存在：\n{path}\n\n是否仍然保存该标签？",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No
            )
            if reply != QMessageBox.Yes:
                return

        self.result_data = {
            "name": name,
            "path": os.path.normpath(path),
            "extensions": exts,
            "default_sort": sort_val
        }
        self.accept()

    def get_data(self) -> Dict[str, Any]:
        return getattr(self, "result_data", {})
