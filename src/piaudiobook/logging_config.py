"""Global logging configuration for the PiAudiobook project."""

import logging
import sys
from typing import Literal

LogLevel = int | Literal["CRITICAL", "ERROR", "WARNING", "INFO", "DEBUG", "NOTSET"]

def setup_logging(level: LogLevel = logging.DEBUG) -> None:
    """Sets up global logging configuration."""
    handler = logging.StreamHandler(sys.stdout)
    formatter = logging.Formatter(
        fmt="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
    )
    handler.setFormatter(formatter)

    root = logging.getLogger()
    root.setLevel(level)
    root.handlers.clear()      # clear default handlers if re-run
    root.addHandler(handler)
