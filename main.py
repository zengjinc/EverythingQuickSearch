import os
import sys
import ctypes
import traceback

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from core.logger import setup_logger, get_logger
from core.config_manager import ConfigManager
from core.everything_client import EverythingClient
from ui.main_window import MainWindow

logger = setup_logger()


def setup_windows_environment():
    """Sets up Windows taskbar model ID and DPI scaling."""
    try:
        # Set AppUserModelID so taskbar groups properly with its own icon
        app_id = "Voidtools.EverythingFilterTool.1.0"
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(app_id)
        logger.debug(f"Set AppUserModelID: {app_id}")
    except Exception as e:
        logger.warning(f"Could not set AppUserModelID: {e}")


def exception_hook(exctype, value, tb):
    """Global exception hook to ensure any unhandled crash is logged to app.log."""
    err_msg = "".join(traceback.format_exception(exctype, value, tb))
    logger.critical(f"Unhandled Exception occurred:\n{err_msg}")
    print(err_msg, file=sys.stderr)
    sys.__excepthook__(exctype, value, tb)


def main():
    sys.excepthook = exception_hook
    logger.info("Application starting up...")

    setup_windows_environment()

    # Create Qt Application
    app = QApplication(sys.argv)
    app.setApplicationName("EverythingQuickSearch")
    app.setApplicationDisplayName("Everything快搜")

    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        icon_path = os.path.join(sys._MEIPASS, "assets", "app.ico")
    else:
        icon_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "app.ico")
    if os.path.exists(icon_path):
        app.setWindowIcon(QIcon(icon_path))

    # Important: Do not quit when window is hidden/closed into tray
    app.setQuitOnLastWindowClosed(False)

    # Initialize Core Services
    config_manager = ConfigManager()
    everything_client = EverythingClient()

    # Launch Everything service in background if installed but not running
    everything_client.ensure_everything_running()

    # Create and display Main Window
    window = MainWindow(config_manager, everything_client)

    start_minimized = "--minimized" in sys.argv or "--tray" in sys.argv
    if start_minimized:
        logger.info("Starting directly into system tray")
        window.hide_to_tray()
    else:
        logger.info("Displaying main window")
        window.activate_and_show()

    # Start Qt Event Loop
    exit_code = app.exec()
    logger.info(f"Application event loop ended with exit code: {exit_code}")
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
