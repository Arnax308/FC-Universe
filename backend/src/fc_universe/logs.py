"""The app's own log lines in the window it runs in."""

import logging
import sys


def show_logs() -> None:
    """Show INFO logs (e.g. save syncing) next to uvicorn's."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    logger = logging.getLogger("fc_universe")
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(levelname)s:     [fc_universe] %(message)s"))
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
