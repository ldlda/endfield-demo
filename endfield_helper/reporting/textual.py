"""Textual log pane and flyouts for automation reports."""

import logging
from collections.abc import Callable

from textual.app import App, ComposeResult
from textual.widgets import RichLog, TabPane

from endfield_helper.reporting import Reporter


class LogPage(TabPane):
    def __init__(self) -> None:
        super().__init__("Logs", id="logs_tab")

    def compose(self) -> ComposeResult:
        yield RichLog(wrap=True)


class WorkspaceLogHandler(logging.Handler):
    def __init__(self, app: App) -> None:
        super().__init__()
        self.app = app

    def emit(self, record: logging.LogRecord) -> None:
        self.app.query_one(LogPage).query_one(RichLog).write(self.format(record))


def workspace_reporter(app: App) -> Reporter:
    """Show reports in the workspace log and as Textual notifications."""
    # Scope the handler to this app instance so closing it releases its widgets.
    logger = logging.Logger("endfield_helper.workspace", logging.INFO)  # noqa: LOG001
    handler = WorkspaceLogHandler(app)
    handler.setFormatter(logging.Formatter("%(asctime)s %(message)s", "%H:%M:%S"))
    logger.addHandler(handler)

    async def flyout(
        message: str, title: str, on_clicked: Callable[[], object] | None
    ) -> None:
        # Textual's notifications are informational; its action buttons own input.
        app.notify(message, title=title)

    return Reporter(logger, flyout)
