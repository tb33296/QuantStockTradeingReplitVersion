"""
Logging engine with rotating file handlers.
All modules obtain their logger via get_logger().
"""

import logging
import os
from logging.handlers import RotatingFileHandler

from config.config import (
    LOG_FOLDER,
    LOG_LEVEL,
    LOG_MAX_BYTES,
    LOG_BACKUP_COUNT,
    LOG_FORMAT,
    LOG_DATE_FORMAT,
)

_initialized: bool = False


def _ensure_log_folder() -> None:
    os.makedirs(LOG_FOLDER, exist_ok=True)


def setup_logging() -> None:
    """Initialize root logging once. Call from main.py at startup."""
    global _initialized
    if _initialized:
        return
    _initialized = True

    _ensure_log_folder()

    level = getattr(logging, LOG_LEVEL.upper(), logging.INFO)
    formatter = logging.Formatter(fmt=LOG_FORMAT, datefmt=LOG_DATE_FORMAT)

    root = logging.getLogger()
    root.setLevel(level)

    if root.handlers:
        root.handlers.clear()

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    console_handler.setLevel(level)
    root.addHandler(console_handler)

    file_handler = RotatingFileHandler(
        filename=os.path.join(LOG_FOLDER, "platform.log"),
        maxBytes=LOG_MAX_BYTES,
        backupCount=LOG_BACKUP_COUNT,
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)
    file_handler.setLevel(level)
    root.addHandler(file_handler)

    signal_handler = RotatingFileHandler(
        filename=os.path.join(LOG_FOLDER, "signals.log"),
        maxBytes=LOG_MAX_BYTES,
        backupCount=LOG_BACKUP_COUNT,
        encoding="utf-8",
    )
    signal_handler.setFormatter(formatter)
    signal_handler.setLevel(logging.DEBUG)
    logging.getLogger("signal").addHandler(signal_handler)

    error_handler = RotatingFileHandler(
        filename=os.path.join(LOG_FOLDER, "errors.log"),
        maxBytes=LOG_MAX_BYTES,
        backupCount=LOG_BACKUP_COUNT,
        encoding="utf-8",
    )
    error_handler.setFormatter(formatter)
    error_handler.setLevel(logging.ERROR)
    root.addHandler(error_handler)


def get_logger(name: str) -> logging.Logger:
    """Return a named logger. Always call setup_logging() first."""
    return logging.getLogger(name)
