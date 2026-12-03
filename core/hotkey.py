import ctypes
from ctypes import wintypes
from typing import Dict, Tuple, Optional
import win32con

user32 = ctypes.windll.user32

# Win32 MOD constants
MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_WIN = 0x0008
MOD_NOREPEAT = 0x4000

# Common Virtual Key Code mapping
VK_MAPPING: Dict[str, int] = {
    "SPACE": win32con.VK_SPACE,
    "RETURN": win32con.VK_RETURN,
    "ENTER": win32con.VK_RETURN,
    "ESCAPE": win32con.VK_ESCAPE,
    "ESC": win32con.VK_ESCAPE,
    "TAB": win32con.VK_TAB,
    "BACKSPACE": win32con.VK_BACK,
    "DELETE": win32con.VK_DELETE,
    "DEL": win32con.VK_DELETE,
    "INSERT": win32con.VK_INSERT,
    "INS": win32con.VK_INSERT,
    "UP": win32con.VK_UP,
    "DOWN": win32con.VK_DOWN,
    "LEFT": win32con.VK_LEFT,
    "RIGHT": win32con.VK_RIGHT,
    "PAGEUP": win32con.VK_PRIOR,
    "PAGEDOWN": win32con.VK_NEXT,
    "HOME": win32con.VK_HOME,
    "END": win32con.VK_END,
}
# Add F1 - F24
for i in range(1, 25):
    VK_MAPPING[f"F{i}"] = getattr(win32con, f"VK_F{i}", 0x70 + i - 1)


def parse_hotkey_string(hotkey_str: str) -> Optional[Tuple[int, int]]:
    """
    Parses a hotkey string like 'Ctrl+Shift+F' or 'Alt+1' into (modifiers, vk_code).
    """
    if not hotkey_str:
        return None

    parts = [p.strip().upper() for p in hotkey_str.split("+") if p.strip()]
    if not parts:
        return None

    modifiers = MOD_NOREPEAT
    key_part = None

    for p in parts:
        if p in ("CTRL", "CONTROL"):
            modifiers |= MOD_CONTROL
        elif p in ("ALT", "MENU"):
            modifiers |= MOD_ALT
        elif p == "SHIFT":
            modifiers |= MOD_SHIFT
        elif p in ("WIN", "WINDOWS", "SUPER"):
            modifiers |= MOD_WIN
        else:
            key_part = p

    if not key_part:
        return None

    if key_part in VK_MAPPING:
        vk = VK_MAPPING[key_part]
    elif len(key_part) == 1:
        vk = ord(key_part)
    else:
        return None

    return modifiers, vk


class GlobalHotkeyManager:
    """Manages system-wide global hotkeys using Win32 API."""

    def __init__(self, hwnd: int):
        self.hwnd = hwnd
        self._registered_hotkeys: Dict[int, Tuple[int, int, str]] = {}

    def register(self, hotkey_id: int, hotkey_str: str) -> bool:
        """Registers a global hotkey with a given ID."""
        parsed = parse_hotkey_string(hotkey_str)
        if not parsed:
            print(f"[Hotkey] Invalid hotkey format: {hotkey_str}")
            return False

        modifiers, vk = parsed

        # If already registered with this ID, unregister first
        self.unregister(hotkey_id)

        success = bool(user32.RegisterHotKey(
            self.hwnd,
            hotkey_id,
            modifiers,
            vk
        ))

        if success:
            self._registered_hotkeys[hotkey_id] = (modifiers, vk, hotkey_str)
        else:
            err = ctypes.GetLastError()
            print(f"[Hotkey] Failed to register '{hotkey_str}' (ID={hotkey_id}): Win32 Error {err}")

        return success

    def unregister(self, hotkey_id: int) -> bool:
        """Unregisters the hotkey with the given ID."""
        if hotkey_id in self._registered_hotkeys:
            res = bool(user32.UnregisterHotKey(self.hwnd, hotkey_id))
            del self._registered_hotkeys[hotkey_id]
            return res
        return False

    def unregister_all(self):
        """Unregisters all managed hotkeys."""
        for hid in list(self._registered_hotkeys.keys()):
            self.unregister(hid)
