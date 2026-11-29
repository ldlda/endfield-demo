"""Inspect and edit configured schedules."""

from textual import on
from textual.app import ComposeResult
from textual.containers import VerticalScroll
from textual.widgets import (
    Button,
    Label,
    Static,
    TabPane,
)

from endfield_helper.config import Config
from endfield_helper.schedules.editor import ScheduleEditor
from endfield_helper.schedules.model import Schedule


class SchedulePage(TabPane):
    """Apply schedule edits to the same config used by workspace Save."""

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
            for index, schedule in enumerate(self.config.schedules):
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
                    f"{schedule.name}: {', '.join(schedule.task_ids)}\n"
                    f"Daily at {schedule.timing.at.isoformat()} (local time)\n"
                    f"{catch_up} · {retry}",
                    markup=False,
                )
                yield Button("Edit schedule", id=f"edit-schedule-{index}")

    @on(Button.Pressed, "Button")
    def edit_schedule(self, event: Button.Pressed) -> None:
        event.stop()
        button_id = event.button.id or ""
        index = int(button_id.removeprefix("edit-schedule-"))
        schedule = self.config.schedules[index]

        async def apply(updated: Schedule | None) -> None:
            if updated is not None:
                self.config.schedules[index] = updated
                await self.recompose()

        self.app.push_screen(ScheduleEditor(schedule, self.config.tasks), apply)
