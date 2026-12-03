import os
import sys
import logging
from logging.handlers import RotatingFileHandler

LOG_FILE_NAME = "app.log"


def setup_logger(log_dir: str = None) -> logging.Logger:
    """
    Sets up a global logger writing to both console and a rotating log file.
    """
    if log_dir is None:
        if getattr(sys, "frozen", False):
            log_dir = os.path.dirname(sys.executable)
        else:
            log_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

    log_path = os.path.join(log_dir, LOG_FILE_NAME)

    logger = logging.getLogger("EverythingFilter")
    logger.setLevel(logging.DEBUG)

    # Avoid adding duplicate handlers if called multiple times
    if logger.handlers:
        return logger

    # Formatter with timestamp, level, thread name, and module
    formatter = logging.Formatter(
        "[%(asctime)s.%(msecs)03d] [%(levelname)s] [%(threadName)s] [%(name)s.%(module)s]: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )

    # 1. Rotating File Handler (up to 5MB, 3 backups)
    try:
        file_handler = RotatingFileHandler(
            log_path, maxBytes=5 * 1024 * 1024, backupCount=3, encoding="utf-8"
        )
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)
    except Exception as e:
        print(f"[Logger] Warning: Could not initialize file handler at {log_path}: {e}")

    # 2. Console Handler (stdout)
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    logger.info("=" * 60)
    logger.info("EverythingFilter Application Logging Initialized")
    logger.info(f"Log file location: {log_path}")
    logger.info(f"Python: {sys.version} on {sys.platform}")
    logger.info(f"Current Working Directory: {os.getcwd()}")
    logger.info("=" * 60)

    return logger


def get_logger() -> logging.Logger:
    """Returns the application logger."""
    logger = logging.getLogger("EverythingFilter")
    if not logger.handlers:
        return setup_logger()
    return logger


def get_log_file_path() -> str:
    """Returns the absolute path of the current log file."""
    if getattr(sys, "frozen", False):
        base_dir = os.path.dirname(sys.executable)
    else:
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base_dir, LOG_FILE_NAME)
