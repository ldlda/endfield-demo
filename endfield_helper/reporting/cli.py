"""Reporting destinations for console and background task runs."""

import logging
import sys
from collections.abc import Generator
from contextlib import contextmanager

from endfield_helper.reporting import Reporter
from endfield_helper.reporting.paths import log_directory


@contextmanager
def task_reporting(*, notify: bool) -> Generator[Reporter]:
    """Keep console output on stderr and give GUI launchers a persistent log."""
    logger = logging.getLogger("endfield_helper.task_run")
    logger.setLevel(logging.INFO)
    logger.propagate = False
    handler: logging.Handler
    if sys.stderr is None:
        directory = log_directory()
        directory.mkdir(parents=True, exist_ok=True)
        handler = logging.FileHandler(directory / "tasks.log", encoding="utf-8")
    else:
        handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logger.addHandler(handler)
    try:
        flyout = None
        if notify:
            from endfield_helper.reporting.desktop import DesktopFlyouts

            flyout = DesktopFlyouts()
        yield Reporter(logger, flyout)
    finally:
        logger.removeHandler(handler)
        handler.close()
