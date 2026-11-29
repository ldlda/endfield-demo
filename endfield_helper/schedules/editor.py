"""Edit settings for an existing schedule."""

from collections.abc import Callable
from typing import ClassVar, Final
from uuid import uuid4

from textual import on
from textual.app import ComposeResult
from textual.binding import BindingType
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.widgets import (
    Button,
    Checkbox,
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
from endfield_helper.ui.components.check_list import CheckList

DELAY_UNITS = [("Seconds", 1), ("Minutes", 60), ("Hours", 3600)]


class ScheduleEditor(Vertical):
    """Create or edit a schedule in the workspace."""

    DEFAULT_CSS = """
    ScheduleEditor { height: 1fr; }
    #schedule-editor-title { text-style: bold; margin: 1 0; }
    #schedule-fields { height: 1fr; scrollbar-gutter: stable; }
    #schedule-fields > Input, #schedule-fields > Select { margin-bottom: 1; }
    #schedule-fields > #task-search { margin-bottom: 0; }
    #schedule-task { height: 6; scrollbar-gutter: stable; }
    #task-selection-summary { color: $text-muted; margin-bottom: 1; }
    #schedule-catch-up { width: 100%; height: auto; text-wrap: wrap; margin-bottom: 1; }
    #schedule-actions { height: 3; align-horizontal: right; }
    #schedule-actions Button { margin-left: 1; }
    #schedule-error { height: auto; max-height: 3; color: $error; overflow-y: auto; }
    #retry-toggle, #retry-fields { height: auto; }
    #retry-toggle { align-vertical: middle; }
    #retry-toggle Switch { margin-left: 1; }
    #retry-fields Vertical { width: 1fr; height: auto; margin-right: 1; }
    #retry-delay-inputs { height: auto; }
    #retry-delay-inputs Input { width: 1fr; }
    #retry-delay-unit { width: 11; }
    """
    BINDINGS: ClassVar[list[BindingType]] = [("escape", "cancel", "Cancel")]

    def __init__(
        self,
        schedule: Schedule | None,
        tasks: list[Task],
        on_finish: Callable[[Schedule | None], None],
    ) -> None:
        super().__init__()
        self.schedule: Final = schedule
        self.tasks: Final = tasks
        self.on_finish: Final = on_finish
        self.visible_tasks = tasks
        self.selected_task_ids = list(schedule.task_ids) if schedule else []

    def task_options(self) -> list[tuple[str, str, bool]]:
        """Show task IDs alongside names so duplicate names are distinguishable."""
        return [
            (f"{task.name} ({task.id})", task.id, task.id in self.selected_task_ids)
            for task in self.visible_tasks
        ]

    def compose(self) -> ComposeResult:
        yield Label(
            "Edit schedule" if self.schedule is not None else "Add schedule",
            id="schedule-editor-title",
        )
        with VerticalScroll(id="schedule-fields", can_focus=False):
            yield from self.compose_fields()
        yield Static("", id="schedule-error", markup=False)
        with Horizontal(id="schedule-actions"):
            yield Button("Cancel", id="cancel-schedule")
            yield Button("Apply", variant="primary", id="apply-schedule")

    def compose_fields(self) -> ComposeResult:
        """Keep the form scrollable while the actions stay visible."""
        schedule = self.schedule
        retry = schedule.retry if schedule is not None else None
        yield Label("Schedule name")
        yield Input(schedule.name if schedule else "", id="schedule-name")
        yield Label("Tasks")
        yield Input(placeholder="Search by task name or ID", id="task-search")
        yield CheckList(
            *self.task_options(),
            id="schedule-task",
        )
        yield Static(
            f"{len(self.selected_task_ids)} selected",
            id="task-selection-summary",
        )
        yield Label("Daily local time (HH:MM or HH:MM:SS)")
        yield Input(
            schedule.timing.at.isoformat() if schedule else "", id="schedule-time"
        )
        yield Checkbox(
            "Run task as soon as possible after a scheduled start is missed",
            value=schedule.catch_up if schedule else False,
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
                    yield Label("Delay")
                    # Use the largest exact unit so opening and applying never rounds.
                    seconds = retry.delay_seconds if retry else 0
                    unit = next(
                        (
                            factor
                            for _, factor in reversed(DELAY_UNITS)
                            if seconds and seconds % factor == 0
                        ),
                        60,
                    )
                    with Horizontal(id="retry-delay-inputs"):
                        yield Input(
                            str(seconds // unit) if retry else "",
                            type="integer",
                            id="retry-delay",
                            disabled=retry is None,
                        )
                        yield Select(
                            DELAY_UNITS,
                            value=unit,
                            allow_blank=False,
                            id="retry-delay-unit",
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
        self.query_one("#retry-delay-unit", Select).disabled = not event.value

    @on(Button.Pressed, "#apply-schedule")
    def apply(self) -> None:
        """Validate the whole form before returning an edit to the page."""
        count = self.query_one("#retry-count", Input).value.strip()
        delay = self.query_one("#retry-delay", Input).value.strip()
        unit = self.query_one("#retry-delay-unit", Select).value
        retry_enabled = self.query_one("#retry-enabled", Switch).value
        self.remember_task_selection()
        catch_up = self.query_one("#schedule-catch-up", Checkbox).value
        try:
            if retry_enabled and (not count or not delay or unit is Select.NULL):
                raise ValueError("Enter both a retry count and a delay.")
            retry = (
                {"count": int(count), "delay_seconds": int(delay) * unit}
                if retry_enabled and isinstance(unit, int)
                else None
            )
            schedule = Schedule.model_validate(
                {
                    "id": self.schedule.id
                    if self.schedule
                    else f"schedule-{uuid4().hex}",
                    "name": self.query_one("#schedule-name", Input).value.strip(),
                    "task_ids": self.selected_task_ids,
                    "timing": {
                        "at": self.query_one("#schedule-time", Input).value.strip()
                    },
                    "catch_up": catch_up,
                    "retry": retry,
                }
            )
        except ValueError as error:
            self.query_one("#schedule-error", Static).update(str(error))
            return
        self.on_finish(schedule)

    @on(Button.Pressed, "#cancel-schedule")
    def action_cancel(self) -> None:
        self.on_finish(None)
