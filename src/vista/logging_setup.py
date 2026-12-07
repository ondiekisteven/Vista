"""Application-wide file logging and uncaught exception capture."""

import logging
import sys
import threading
from logging.handlers import RotatingFileHandler

from PySide6.QtCore import QtMsgType, qInstallMessageHandler

from .app_settings import DATA_DIR


logs_dir = DATA_DIR / "logs"
logs_dir.mkdir(parents=True, exist_ok=True)

LOG_FILE = logs_dir / "vista.log"
_configured = False


def configure_logging():
    """Configure a rotating log in Vista's per-user data directory."""
    global _configured
    if _configured:
        return logging.getLogger("vista")

    logger = logging.getLogger("vista")
    logger.setLevel(logging.INFO)
    logger.propagate = False
    if not logger.handlers:
        handler = RotatingFileHandler(
            LOG_FILE, maxBytes=5 * 1024 * 1024, backupCount=3, encoding="utf-8"
        )
        handler.setFormatter(logging.Formatter(
            "%(asctime)s %(levelname)s [%(threadName)s] %(name)s: %(message)s"
        ))
        logger.addHandler(handler)

    def exception_hook(exc_type, exc_value, exc_traceback):
        if issubclass(exc_type, KeyboardInterrupt):
            sys.__excepthook__(exc_type, exc_value, exc_traceback)
            return
        logger.critical("Uncaught exception", exc_info=(exc_type, exc_value, exc_traceback))

    def thread_exception_hook(args):
        logger.critical(
            "Uncaught exception in thread %s", args.thread.name if args.thread else "unknown",
            exc_info=(args.exc_type, args.exc_value, args.exc_traceback),
        )

    def unraisable_hook(args):
        logger.error("Unraisable exception in %r", args.object,
                     exc_info=(args.exc_type, args.exc_value, args.exc_traceback))

    def qt_message_handler(message_type, context, message):
        if message_type == QtMsgType.QtDebugMsg:
            logger.debug("Qt: %s", message)
        elif message_type == QtMsgType.QtInfoMsg:
            logger.info("Qt: %s", message)
        elif message_type == QtMsgType.QtWarningMsg:
            logger.warning("Qt: %s", message)
        elif message_type == QtMsgType.QtCriticalMsg:
            logger.error("Qt: %s", message)
        else:
            logger.critical("Qt fatal: %s", message)

    sys.excepthook = exception_hook
    threading.excepthook = thread_exception_hook
    sys.unraisablehook = unraisable_hook
    qInstallMessageHandler(qt_message_handler)
    _configured = True
    logger.info("Logging initialized; log file: %s", LOG_FILE)
    return logger


def get_logger(name):
    """Get a namespaced Vista logger; configure it on first use if necessary."""
    if not _configured:
        configure_logging()
    return logging.getLogger(f"vista.{name}")
