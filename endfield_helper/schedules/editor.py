"""Edit settings for an existing schedule."""

from typing import ClassVar, Final

from textual import on
from textual.app import ComposeResult
from textual.binding import BindingType
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import (
    Button,
    Collapsible,
    Input,
    Label,
    Select,
    SelectionList,
    Static,
    Switch,
)

from endfield_helper.schedules.model import Schedule
from endfield_helper.tasks.model import Task


class ScheduleEditor(ModalScreen[Schedule | None]):
    """Return a validated schedule with the same ID as the original."""

    CSS = """
    ScheduleEditor { align: center middle; }
    ScheduleEditor > Vertical {
        width: 68; max-width: 100%; height: 30; max-height: 100%;
        padding: 0 1; background: $surface; border: round $accent;
    }
    #schedule-editor-title { text-style: bold; margin: 1 0; }
    #schedule-fields { height: 1fr; scrollbar-gutter: stable; }
    #schedule-fields > Input, #schedule-fields > Select { margin-bottom: 1; }
    #schedule-fields > #task-search { margin-bottom: 0; }
    #schedule-task { height: 6; scrollbar-gutter: stable; }
    #task-selection-summary { color: $text-muted; margin-bottom: 1; }
    #schedule-actions { height: 3; align-horizontal: right; }
    #schedule-actions Button { margin-left: 1; }
    #schedule-error { height: auto; max-height: 3; color: $error; overflow-y: auto; }
    #retry-toggle, #retry-fields { height: auto; }
    #retry-toggle { align-vertical: middle; }
    #retry-toggle Switch { margin-left: 1; }
    #retry-fields Vertical { width: 1fr; height: auto; margin-right: 1; }
    """
    BINDINGS: ClassVar[list[BindingType]] = [("escape", "cancel", "Cancel")]

    def __init__(self, schedule: Schedule, tasks: list[Task]) -> None:
        super().__init__()
        self.schedule: Final[Schedule] = schedule
        self.tasks: Final[list[Task]] = tasks
        self.visible_tasks = tasks
        self.selected_task_ids = list(schedule.task_ids)

    def task_options(self) -> list[tuple[str, str, bool]]:
        """Show task IDs alongside names so duplicate names are distinguishable."""
        return [
            (f"{task.name} ({task.id})", task.id, task.id in self.selected_task_ids)
            for task in self.visible_tasks
        ]

    def compose(self) -> ComposeResult:
        with Vertical():
            yield Label("Edit schedule", id="schedule-editor-title")
            with VerticalScroll(id="schedule-fields", can_focus=False):
                yield from self.compose_fields()
            yield Static("", id="schedule-error", markup=False)
            with Horizontal(id="schedule-actions"):
                yield Button("Cancel", id="cancel-schedule")
                yield Button("Apply", variant="primary", id="apply-schedule")

    def compose_fields(self) -> ComposeResult:
        """Keep the form scrollable while the actions stay visible."""
        retry = self.schedule.retry
        yield Label("Schedule name")
        yield Input(self.schedule.name, id="schedule-name")
        yield Label("Tasks")
        yield Input(placeholder="Search by task name or ID", id="task-search")
        yield SelectionList[str](
            *self.task_options(),
            id="schedule-task",
        )
        yield Static(
            f"{len(self.selected_task_ids)} selected",
            id="task-selection-summary",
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
        with Collapsible(title="Advanced"):
            with Horizontal(id="retry-toggle"):
                yield Label("Retry after failure")
                yield Switch(retry is not None, id="retry-enabled")
            with Horizontal(id="retry-fields"):
                with Vertical():
                    yield Label("Retry count")
                    yield Input(
                        str(retry.count) if retry else "",
                        type="integer",
                        id="retry-count",
                        disabled=retry is None,
                    )
                with Vertical():
                    yield Label("Delay (seconds)")
                    yield Input(
                        str(retry.delay_seconds) if retry else "",
                        type="integer",
                        id="retry-delay",
                        disabled=retry is None,
                    )

    def remember_task_selection(self) -> None:
        """Capture visible changes without dropping selections hidden by search."""
        visible_ids = {task.id for task in self.visible_tasks}
        selected = self.query_one("#schedule-task", SelectionList).selected
        remembered = [
            task_id
            for task_id in self.selected_task_ids
            if task_id not in visible_ids or task_id in selected
        ]
        self.selected_task_ids = list(dict.fromkeys([*remembered, *selected]))

    @on(SelectionList.SelectedChanged, "#schedule-task")
    def update_task_count(self) -> None:
        self.remember_task_selection()
        self.query_one("#task-selection-summary", Static).update(
            f"{len(self.selected_task_ids)} selected"
        )

    @on(Input.Changed, "#task-search")
    def filter_tasks(self, event: Input.Changed) -> None:
        self.remember_task_selection()
        query = event.value.strip().casefold()
        self.visible_tasks = [
            task
            for task in self.tasks
            if query in task.name.casefold() or query in task.id.casefold()
        ]
        picker = self.query_one("#schedule-task", SelectionList)
        picker.clear_options()
        picker.add_options(self.task_options())

    @on(Switch.Changed, "#retry-enabled")
    def toggle_retry(self, event: Switch.Changed) -> None:
        self.query_one("#retry-count", Input).disabled = not event.value
        self.query_one("#retry-delay", Input).disabled = not event.value

    @on(Button.Pressed, "#apply-schedule")
    def apply(self) -> None:
        """Validate the whole form before returning an edit to the page."""
        count = self.query_one("#retry-count", Input).value.strip()
        delay = self.query_one("#retry-delay", Input).value.strip()
        retry_enabled = self.query_one("#retry-enabled", Switch).value
        self.remember_task_selection()
        try:
            if retry_enabled and (not count or not delay):
                raise ValueError("Enter both a retry count and a delay in seconds.")
            retry = (
                {"count": int(count), "delay_seconds": int(delay)}
                if retry_enabled
                else None
            )
            schedule = Schedule.model_validate(
                {
                    "id": self.schedule.id,
                    "name": self.query_one("#schedule-name", Input).value.strip(),
                    "task_ids": self.selected_task_ids,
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
