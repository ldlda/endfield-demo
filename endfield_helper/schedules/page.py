"""Read-only view of desired schedules and execution policies."""

from textual.app import ComposeResult
from textual.containers import VerticalScroll
from textual.widgets import (
    Label,
    Static,
    TabPane,
)

from endfield_helper.config import Config


class SchedulePage(TabPane):
    """Placeholder for inspecting and configuring schedules."""

    def __init__(self, config: Config):
        super().__init__("Schedule", id="schedule_tab")
        self.config = config

    def compose(self) -> ComposeResult:
        with VerticalScroll():
            yield Label(
                "No scheduler connected. Configured schedules are not registered with Windows."
            )
            if not self.config.schedules:
                yield Label("No schedules configured. Tasks can still be run manually.")
            for schedule in self.config.schedules:
                retry = (
                    f"{schedule.retry.count} retries, {schedule.retry.delay_seconds}s apart"
                    if schedule.retry is not None
                    else "No retries"
                )
                catch_up = (
                    "Run once after a missed start"
                    if schedule.catch_up
                    else "Skip missed starts"
                )
                yield Static(
                    f"{schedule.name}: {schedule.task_id}\n"
                    f"Daily at {schedule.timing.at.isoformat()} (local time)\n"
                    f"{catch_up} · {retry}",
                    markup=False,
                )
