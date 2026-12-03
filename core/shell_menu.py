import os
import sys
import ctypes
from typing import Union, Tuple, Any
import win32gui
import win32con
from win32com.shell import shell, shellcon
from core.logger import get_logger

logger = get_logger()


def show_native_context_menu(hwnd: int, file_path: str, pt_screen: Union[Tuple[int, int], Any]) -> bool:
    """
    Displays the authentic Windows Explorer native right-click context menu
    for the specified file or folder at screen coordinates pt_screen.
    Full support for 7-Zip, Git, VSCode, Open, Copy, Delete, Properties, etc.
    """
    if not file_path or not os.path.exists(file_path):
        logger.warning(f"[ShellMenu] File does not exist: {file_path}")
        return False

    if hasattr(pt_screen, "x") and hasattr(pt_screen, "y"):
        x, y = int(pt_screen.x()), int(pt_screen.y())
    else:
        x, y = int(pt_screen[0]), int(pt_screen[1])

    norm_path = os.path.abspath(file_path)
    parent_dir, file_name = os.path.split(norm_path.rstrip("\\/"))

    if not parent_dir or not file_name:
        parent_dir = norm_path
        file_name = ""

    hmenu = None
    try:
        desktop = shell.SHGetDesktopFolder()
        _, folder_pidl, _ = desktop.ParseDisplayName(0, None, parent_dir)
        folder = desktop.BindToObject(folder_pidl, None, shell.IID_IShellFolder)

        if file_name:
            _, item_pidl, _ = folder.ParseDisplayName(0, None, file_name)
            child_pidls = [item_pidl]
        else:
            child_pidls = []

        _, context_menu = folder.GetUIObjectOf(
            hwnd, child_pidls, shell.IID_IContextMenu, 0
        )

        hmenu = win32gui.CreatePopupMenu()
        flags = shellcon.CMF_NORMAL | shellcon.CMF_EXPLORE

        context_menu.QueryContextMenu(hmenu, 0, 1, 0x7FFF, flags)

        # Set foreground window so clicking away dismisses the menu properly
        try:
            win32gui.SetForegroundWindow(hwnd)
        except Exception:
            pass

        cmd_id = win32gui.TrackPopupMenu(
            hmenu,
            win32con.TPM_LEFTALIGN | win32con.TPM_RETURNCMD | win32con.TPM_RIGHTBUTTON,
            x, y, 0, hwnd, None
        )

        if cmd_id > 0:
            logger.info(f"[ShellMenu] Invoking shell command id {cmd_id - 1} for {norm_path}")
            invoke_info = (
                0,
                hwnd,
                cmd_id - 1,
                None,
                parent_dir,
                win32con.SW_SHOWNORMAL,
                0,
                0
            )
            context_menu.InvokeCommand(invoke_info)

        return True

    except Exception as e:
        logger.error(f"[ShellMenu] Error invoking native context menu for {norm_path}: {e}", exc_info=True)
        return False
    finally:
        if hmenu:
            try:
                win32gui.DestroyMenu(hmenu)
            except Exception:
                pass
