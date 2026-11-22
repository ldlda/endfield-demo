"""Task creation and editing without depending on a particular automation."""

from typing import ClassVar
from uuid import uuid4

from textual import on
from textual.app import ComposeResult
from textual.binding import BindingType
from textual.containers import Horizontal, VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import Button, Input, Label, Select, Static

from endfield_helper.app.model import AppModel
from endfield_helper.tasks.model import Task


class TaskEditor(ModalScreen[Task | None]):
    """Collect explicit choices, save through the model, and return the task."""

    BINDINGS: ClassVar[list[BindingType]] = [("escape", "cancel", "Cancel")]
    DEFAULT_CSS = """
    TaskEditor { align: center middle; }
    #task-form {
        width: 64; max-width: 100%; height: auto; max-height: 100%;
        padding: 1 2; border: solid $accent; background: $surface;
    }
    #form-title { text-style: bold; margin-bottom: 1; }
    #task-form Input, #task-form Select { margin-bottom: 1; }
    #form-error { min-height: 2; height: auto; color: $error; }
    #form-actions { height: auto; }
    #form-actions Button { width: 1fr; margin-right: 1; }
    """

    def __init__(
        self,
        model: AppModel,
        task: Task | None = None,
        *,
        profile_id: str | None = None,
    ) -> None:
        super().__init__()
        self.model = model
        self.editing_task = task
        self.initial_profile_id = task.profile_id if task else profile_id

    def compose(self) -> ComposeResult:
        task = self.editing_task
        with VerticalScroll(id="task-form"):
            yield Static("Edit task" if task else "Add task", id="form-title")
            yield Label("Name")
            yield Input(value=task.name if task else "", id="task-name")
            yield Label("Automation")
            yield Select(
                [(key, key) for key in self.model.automations],
                value=task.automation_id if task else Select.NULL,
                prompt="Choose an automation",
                id="task-automation",
            )
            yield Label("Profile")
            yield Select(
                [
                    (profile.name, profile.id)
                    for profile in self.model.profiles.values()
                ],
                value=self.initial_profile_id
                if self.initial_profile_id is not None
                else Select.NULL,
                prompt="Choose a profile",
                id="task-profile",
            )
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
                    "Save task",
                    variant="primary",
                    id="save-task",
                    disabled=not self.model.profiles or not self.model.automations,
                )

    def on_mount(self) -> None:
        self.query_one("#task-name", Input).focus()

    def action_cancel(self) -> None:
        self.dismiss(None)

    @on(Button.Pressed, "#cancel-task")
    def cancel(self, event: Button.Pressed) -> None:
        event.stop()
        self.action_cancel()

    @on(Button.Pressed, "#save-task")
    def save(self, event: Button.Pressed) -> None:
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
        task = Task(
            id=self.editing_task.id if self.editing_task else f"task-{uuid4().hex}",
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
        self.dismiss(task)
