"""Edit settings for an existing schedule."""

from typing import ClassVar

from textual import on
from textual.app import ComposeResult
from textual.binding import BindingType
from textual.containers import Horizontal, VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import Button, Input, Label, Select, SelectionList, Static

from endfield_helper.schedules.model import Schedule
from endfield_helper.tasks.model import Task


class ScheduleEditor(ModalScreen[Schedule | None]):
    """Return a validated schedule with the same ID as the original."""

    CSS = """
    ScheduleEditor { align: center middle; }
    ScheduleEditor > VerticalScroll { width: 64; max-width: 100%; height: auto;
        max-height: 95%; padding: 1 2; background: $surface; border: round $accent; }
    ScheduleEditor Horizontal { height: auto; }
    ScheduleEditor SelectionList { height: auto; max-height: 8; }
    """
    BINDINGS: ClassVar[list[BindingType]] = [("escape", "cancel", "Cancel")]

    def __init__(self, schedule: Schedule, tasks: list[Task]) -> None:
        super().__init__()
        self.schedule = schedule
        self.tasks = tasks

    def compose(self) -> ComposeResult:
        retry = self.schedule.retry
        with VerticalScroll():
            yield Label("Schedule name")
            yield Input(self.schedule.name, id="schedule-name")
            yield Label("Tasks")
            yield SelectionList[str](
                *(
                    (task.name, task.id, task.id in self.schedule.task_ids)
                    for task in self.tasks
                ),
                id="schedule-task",
            )
            yield Label("Daily local time (HH:MM or HH:MM:SS)")
            yield Input(self.schedule.timing.at.isoformat(), id="schedule-time")
            yield Label("After a missed start")
            yield Select(
                [("Run once", True), ("Skip", False)],
                value=self.schedule.catch_up,
                allow_blank=False,
                id="schedule-catch-up",
            )
            yield Label(
                "Retry count and delay in seconds (leave both blank to disable)"
            )
            with Horizontal():
                yield Input(str(retry.count) if retry else "", id="retry-count")
                yield Input(str(retry.delay_seconds) if retry else "", id="retry-delay")
            yield Static("", id="schedule-error", markup=False)
            with Horizontal():
                yield Button("Apply", variant="primary", id="apply-schedule")
                yield Button("Cancel", id="cancel-schedule")

    @on(Button.Pressed, "#apply-schedule")
    def apply(self) -> None:
        """Validate the whole form before returning an edit to the page."""
        count = self.query_one("#retry-count", Input).value.strip()
        delay = self.query_one("#retry-delay", Input).value.strip()
        try:
            retry = (
                {"count": int(count), "delay_seconds": int(delay)}
                if count or delay
                else None
            )
            schedule = Schedule.model_validate(
                {
                    "id": self.schedule.id,
                    "name": self.query_one("#schedule-name", Input).value.strip(),
                    "task_ids": self.query_one(
                        "#schedule-task", SelectionList
                    ).selected,
                    "timing": {
                        "at": self.query_one("#schedule-time", Input).value.strip()
                    },
                    "catch_up": self.query_one("#schedule-catch-up", Select).value,
                    "retry": retry,
                }
            )
        except ValueError as error:
            self.query_one("#schedule-error", Static).update(str(error))
            return
        self.dismiss(schedule)

    @on(Button.Pressed, "#cancel-schedule")
    def action_cancel(self) -> None:
        self.dismiss(None)
