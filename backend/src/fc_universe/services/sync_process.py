"""Syncing the save folder in a process of its own.

Reading a save keeps a processor core busy for about half a minute. Inside the web server that
would hold up every page meanwhile, so it runs next to it:
python -m fc_universe.services.sync_process
"""

import json
import logging
import subprocess
import sys
import threading
from pathlib import Path

from fc_universe.config import settings

SRC = Path(__file__).resolve().parents[2]
START_DELAY = 2  # seconds; the first page goes first

one_at_a_time = threading.Lock()  # two imports of one save would get in each other's way
logger = logging.getLogger(__name__)


def has_save_folder() -> bool:
    return any(d.exists() for d in settings.save_directories)


def sync_saves() -> dict:
    """Run a sync and wait for it. Returns what ``sync_save_folder`` found."""
    with one_at_a_time:
        done = subprocess.run(
            [sys.executable, "-m", "fc_universe.services.sync_process"], cwd=SRC, stdout=subprocess.PIPE,
            creationflags=getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0))  # the log goes to the same window
    if done.returncode:
        raise RuntimeError("Reading the saves failed; the window FC Universe runs in says why")
    return json.loads(done.stdout)


def sync_on_start(prepare) -> None:
    """Import, in the background, every career save that is new or has been saved again since its
    last import, then drop careers whose save is gone (unless kept forever). ``prepare`` runs
    meanwhile, and once more when there was something new."""
    def run():
        try:
            threading.Thread(target=prepare, daemon=True).start()
            if not has_save_folder():
                logger.info("No EA SPORTS FC save folder found")
                return
            found = sync_saves()
            logger.info(f"Save sync: {found}")
            if found["synced"]:
                prepare()
        except Exception:
            logger.exception("Save sync failed")

    timer = threading.Timer(START_DELAY, run)
    timer.daemon = True
    timer.start()


def main() -> None:
    from fc_universe.database import SessionLocal
    from fc_universe.logs import show_logs
    from fc_universe.services.career_admin import sync_save_folder

    show_logs()
    print(json.dumps(sync_save_folder(SessionLocal)))  # plain ASCII, whatever the console's encoding


if __name__ == "__main__":
    main()
