"""
Main entry point for the paper trading platform.
Starts the platform engine and Flask dashboard in separate threads.
"""

import signal
import sys
import threading

from utils.logger import setup_logging, get_logger

setup_logging()
logger = get_logger("main")

from database import db_manager
from core.platform_engine import PlatformEngine
from ui.dashboard import run_dashboard


def main() -> None:
    logger.info("=" * 60)
    logger.info("Paper Trading Platform Starting")
    logger.info("=" * 60)

    db_manager.init_schema()

    engine = PlatformEngine()

    def handle_shutdown(sig, frame):
        logger.info("Shutdown signal received.")
        engine.stop()
        sys.exit(0)

    signal.signal(signal.SIGINT, handle_shutdown)
    signal.signal(signal.SIGTERM, handle_shutdown)

    platform_thread = threading.Thread(
        target=engine.start, name="platform_engine", daemon=True
    )
    platform_thread.start()

    logger.info("Starting Flask dashboard...")
    run_dashboard(platform_engine=engine)


if __name__ == "__main__":
    main()
