import json
import os
import sys
import copy
from typing import List, Dict, Any, Optional

DEFAULT_CONFIG: Dict[str, Any] = {
    "hotkey": "Ctrl+Shift+F",
    "window": {
        "width": 980,
        "height": 640,
        "remember_position": True,
        "x": -1,
        "y": -1
    },
    "tags": [
        {
            "id": "tag_current",
            "name": "当前项目",
            "shortcut": "Alt+1",
            "path": os.path.abspath(os.getcwd()),
            "extensions": "*.py;*.json;*.md;*.bat;*.ico",
            "default_sort": "modified_desc"
        },
        {
            "id": "tag_scripts",
            "name": "游戏脚本",
            "shortcut": "Alt+2",
            "path": "D:\\data\\m1_game_01_bak\\scripts",
            "extensions": "*.lua;*.py;*.bat",
            "default_sort": "modified_desc"
        },
        {
            "id": "tag_assets",
            "name": "美术资源",
            "shortcut": "Alt+3",
            "path": "D:\\data\\m1_game_01_bak\\assets",
            "extensions": "*.png;*.jpg;*.tga;*.psd",
            "default_sort": "name_asc"
        },
        {
            "id": "tag_data",
            "name": "数据配置",
            "shortcut": "Alt+4",
            "path": "D:\\data\\m1_game_01_bak\\Data",
            "extensions": "*.json;*.csv;*.xml;*.kv",
            "default_sort": "modified_desc"
        }
    ]
}


class ConfigManager:
    """Manages application configuration stored in config.json."""

    def __init__(self, config_path: Optional[str] = None):
        if config_path is None:
            if getattr(sys, "frozen", False):
                base_dir = os.path.dirname(sys.executable)
            else:
                base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            config_path = os.path.join(base_dir, "config.json")
        self.config_path = config_path
        self._config: Dict[str, Any] = copy.deepcopy(DEFAULT_CONFIG)
        self.load()

    def load(self) -> Dict[str, Any]:
        """Loads configuration from file or creates default if not existing."""
        if os.path.exists(self.config_path):
            try:
                with open(self.config_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, dict):
                        # Merge with default keys to ensure missing fields are populated
                        self._config = copy.deepcopy(DEFAULT_CONFIG)
                        if "hotkey" in data:
                            self._config["hotkey"] = data["hotkey"]
                        if "window" in data and isinstance(data["window"], dict):
                            self._config["window"].update(data["window"])
                        if "tags" in data and isinstance(data["tags"], list):
                            self._config["tags"] = data["tags"]
            except Exception as e:
                print(f"[ConfigManager] Error reading {self.config_path}: {e}. Using defaults.")
        else:
            if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
                bundled_cfg = os.path.join(sys._MEIPASS, "config.json")
                if os.path.exists(bundled_cfg):
                    try:
                        with open(bundled_cfg, "r", encoding="utf-8") as f:
                            data = json.load(f)
                            if isinstance(data, dict):
                                self._config = data
                    except Exception:
                        pass
            self.save()
        return self._config

    def save(self) -> bool:
        """Saves current configuration to file safely."""
        try:
            temp_path = self.config_path + ".tmp"
            with open(temp_path, "w", encoding="utf-8") as f:
                json.dump(self._config, f, indent=2, ensure_ascii=False)
            if os.path.exists(self.config_path):
                os.replace(temp_path, self.config_path)
            else:
                os.rename(temp_path, self.config_path)
            return True
        except Exception as e:
            print(f"[ConfigManager] Error writing {self.config_path}: {e}")
            return False

    @property
    def hotkey(self) -> str:
        return self._config.get("hotkey", "Ctrl+Shift+F")

    @hotkey.setter
    def hotkey(self, val: str):
        self._config["hotkey"] = val
        self.save()

    @property
    def window_config(self) -> Dict[str, Any]:
        return self._config.get("window", {})

    def update_window_geometry(self, x: int, y: int, width: int, height: int):
        win = self._config.setdefault("window", {})
        win["x"] = x
        win["y"] = y
        win["width"] = width
        win["height"] = height
        self.save()

    @property
    def is_sidebar_collapsed(self) -> bool:
        return self._config.get("window", {}).get("sidebar_collapsed", False)

    def set_sidebar_collapsed(self, collapsed: bool):
        win = self._config.setdefault("window", {})
        win["sidebar_collapsed"] = collapsed
        self.save()

    @property
    def tags(self) -> List[Dict[str, Any]]:
        return self._config.get("tags", [])

    def get_tag_by_id(self, tag_id: str) -> Optional[Dict[str, Any]]:
        for tag in self.tags:
            if tag.get("id") == tag_id:
                return tag
        return None

    def add_tag(self, name: str, path: str, extensions: str, default_sort: str = "modified_desc") -> Dict[str, Any]:
        tags = self._config.setdefault("tags", [])
        idx = len(tags) + 1
        tag_id = f"tag_{int(os.urandom(4).hex(), 16)}"
        shortcut = f"Alt+{idx}" if idx <= 9 else ""
        new_tag = {
            "id": tag_id,
            "name": name,
            "shortcut": shortcut,
            "path": path,
            "extensions": extensions,
            "default_sort": default_sort
        }
        tags.append(new_tag)
        self._normalize_shortcuts()
        self.save()
        return new_tag

    def update_tag(self, tag_id: str, name: str, path: str, extensions: str, default_sort: str = "modified_desc") -> bool:
        tags = self._config.setdefault("tags", [])
        for tag in tags:
            if tag.get("id") == tag_id:
                tag["name"] = name
                tag["path"] = path
                tag["extensions"] = extensions
                tag["default_sort"] = default_sort
                self.save()
                return True
        return False

    def delete_tag(self, tag_id: str) -> bool:
        tags = self._config.setdefault("tags", [])
        for i, tag in enumerate(tags):
            if tag.get("id") == tag_id:
                del tags[i]
                self._normalize_shortcuts()
                self.save()
                return True
        return False

    def reorder_tags(self, new_tags: List[Dict[str, Any]]):
        self._config["tags"] = new_tags
        self._normalize_shortcuts()
        self.save()

    def _normalize_shortcuts(self):
        """Auto-assign Alt+1 to Alt+9 for the first 9 tags."""
        tags = self._config.get("tags", [])
        for i, tag in enumerate(tags):
            if i < 9:
                tag["shortcut"] = f"Alt+{i + 1}"
            else:
                tag["shortcut"] = ""
