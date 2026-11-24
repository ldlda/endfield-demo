"""Route automation reports to logs and optional notifications."""

import logging
from collections.abc import Awaitable, Callable


class Reporter:
    """Log every report and deliver a flyout when a frontend supplies one."""

    def __init__(
        self,
        logger: logging.Logger,
        flyout: Callable[[str, str, Callable[[], object] | None], Awaitable[None]]
        | None = None,
    ) -> None:
        self.logger = logger
        self.flyout = flyout

    async def __call__(
        self,
        message: str,
        *,
        title: str,
        on_clicked: Callable[[], object] | None = None,
    ) -> None:
        self.logger.info("%s: %s", title, message)
        if self.flyout is not None:
            try:
                await self.flyout(message, title, on_clicked)
            except Exception:
                # A desktop session can disappear while the task is still running.
                self.logger.exception("Could not deliver notification")
