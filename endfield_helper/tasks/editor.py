"""Task creation and editing without depending on a particular automation."""

from collections.abc import Awaitable, Callable, Collection
from typing import ClassVar, Final
from uuid import uuid4

from textual import on
from textual.app import ComposeResult
from textual.binding import BindingType
from textual.containers import Horizontal, VerticalScroll
from textual.widgets import Button, Input, Label, Select, Static

from endfield_helper.app.model import AppModel
from endfield_helper.schedules.model import Schedule
from endfield_helper.tasks.model import Task
from endfield_helper.ui.components.check_list import CheckList


def only[T](items: Collection[T]) -> T | None:
    """Return the sole item if there is exactly one."""
    return next(iter(items)) if len(items) == 1 else None


class TaskEditor(VerticalScroll):
    """Collect task settings, save through the model, and return the task."""

    BINDINGS: ClassVar[list[BindingType]] = [("escape", "cancel", "Cancel")]
    DEFAULT_CSS = """
    TaskEditor { height: auto; }
    #form-title { text-style: bold; margin-bottom: 1; }
    TaskEditor Input, TaskEditor Select { margin-bottom: 1; }
    #form-error { min-height: 2; height: auto; color: $error; }
    #form-actions { height: auto; }
    #form-actions Button { width: 1fr; margin-right: 1; }
    #task-schedules { height: auto; max-height: 6; margin-bottom: 1; }
    """

    def __init__(
        self,
        model: AppModel,
        task: Task | None = None,
        *,
        profile_id: str | None = None,
        schedules: list[Schedule] | None = None,
        on_finish: Callable[[Task | None], Awaitable[None]],
    ) -> None:
        super().__init__()
        self.model: Final[AppModel] = model
        self.on_finish: Final = on_finish
        self.editing_task: Final[Task | None] = task
        self.schedules: Final = schedules if schedules is not None else []
        self.initial_schedule_ids: Final = frozenset(
            schedule.id
            for schedule in self.schedules
            if task is not None and task.id in schedule.task_ids
        )
        # The existing task or the Profiles tab can supply an explicit choice.
        initial_profile_id = task.profile_id if task is not None else profile_id
        self.initial_profile_id: Final[str | None] = initial_profile_id

    def compose(self) -> ComposeResult:
        task = self.editing_task
        yield Static("Edit task" if task else "Add task", id="form-title")
        yield Label("Name")
        yield Input(value=task.name if task else "", id="task-name")
        yield Label("Automation")
        automation_selected = (
            task.automation_id if task else only(self.model.automations) or Select.NULL
        )
        yield Select(
            [(key, key) for key in self.model.automations],
            value=automation_selected,
            prompt="Choose an automation",
            id="task-automation",
        )
        yield Label("Profile")
        profile_selected = (
            self.initial_profile_id
            if self.initial_profile_id is not None
            else only(self.model.profiles) or Select.NULL
        )
        yield Select(
            [(profile.name, profile.id) for profile in self.model.profiles.values()],
            value=profile_selected,
            prompt="Choose a profile",
            id="task-profile",
        )
        yield Label("Schedules")
        yield CheckList(
            *(
                (schedule.name, schedule.id, schedule.id in self.initial_schedule_ids)
                for schedule in self.schedules
            ),
            id="task-schedules",
            disabled=not self.schedules,
        )
        if not self.schedules:
            yield Static("No schedules configured.", markup=False)
        yield Static(
            "Create a profile in the Profiles tab before adding a task."
            if not self.model.profiles
            else "",
            id="form-error",
            markup=False,
        )
        with Horizontal(id="form-actions"):
            yield Button("Cancel", id="cancel-task")
            yield Button(
                "Apply",
                variant="primary",
                id="save-task",
                disabled=not self.model.profiles or not self.model.automations,
            )

    def on_mount(self) -> None:
        self.query_one("#task-name", Input).focus()

    async def action_cancel(self) -> None:
        await self.on_finish(None)

    @on(Button.Pressed, "#cancel-task")
    async def cancel(self, event: Button.Pressed) -> None:
        event.stop()
        await self.action_cancel()

    @on(Button.Pressed, "#save-task")
    async def save(self, event: Button.Pressed) -> None:
        event.stop()

        name = self.query_one("#task-name", Input).value.strip()
        automation_id = self.query_one("#task-automation", Select).value
        profile_id = self.query_one("#task-profile", Select).value
        error = self.query_one("#form-error", Static)

        if not name:
            error.update("Enter a task name.")
            self.query_one("#task-name", Input).focus()
            return

        if not isinstance(automation_id, str) or not isinstance(profile_id, str):
            error.update("Choose both an automation and a profile.")
            return

        task_id = self.editing_task.id if self.editing_task else f"task-{uuid4().hex}"
        task = Task(
            id=task_id,
            name=name,
            automation_id=automation_id,
            profile_id=profile_id,
        )

        try:
            if self.editing_task is None:
                self.model.create_task(task)
            else:
                self.model.update_task(task)
        except ValueError as exc:
            error.update(str(exc))
            return
        self.update_schedule_membership(task.id)
        await self.on_finish(task)

    def update_schedule_membership(self, task_id: str) -> None:
        """Write checkbox changes to the schedule records shared by both pages."""
        selected = set(self.query_one("#task-schedules", CheckList).selected)
        added = selected - self.initial_schedule_ids
        removed = self.initial_schedule_ids - selected
        # Apply only toggled memberships so an open form can coexist with edits
        # from the Schedule tab.
        for index, schedule in enumerate(self.schedules):
            if schedule.id in added and task_id not in schedule.task_ids:
                self.schedules[index] = schedule.model_copy(
                    update={"task_ids": [*schedule.task_ids, task_id]}
                )
            elif schedule.id in removed:
                self.schedules[index] = schedule.model_copy(
                    update={
                        "task_ids": [
                            item for item in schedule.task_ids if item != task_id
                        ]
                    }
                )
