"""Task navigation, editing, and actions with optional automation-specific widgets."""

import asyncio
from collections.abc import Awaitable, Callable
from functools import partial
from typing import ClassVar

from rich.text import Text
from textual import on, work
from textual.app import ComposeResult
from textual.binding import BindingType
from textual.containers import Container, Horizontal, VerticalScroll
from textual.events import Resize
from textual.widget import Widget
from textual.widgets import (
    Button,
    OptionList,
    RichLog,
    Static,
    TabbedContent,
    TabPane,
)
from textual.widgets.option_list import Option
from textual.worker import Worker, WorkerCancelled

from endfield_helper.app.model import AppModel
from endfield_helper.automations.model import (
    Automation,
    AutomationCleanupTimeout,
    ClaimResult,
)
from endfield_helper.schedules.model import Schedule
from endfield_helper.tasks.editor import TaskEditor
from endfield_helper.tasks.model import Task
from endfield_helper.ui.components.action_row import ActionRow

type ControlsFactory = Callable[[Automation, Callable[[], None]], Widget | None]


class TasksPage(TabPane):
    """Own task selection, editing, action workers, and optional automation controls.

    Workers belong to this page. Switching tabs leaves them running; removing
    the page or exiting the app cancels them through Textual's worker manager.
    """

    BINDINGS: ClassVar[list[BindingType]] = [
        ("escape", "cancel_run", "Cancel run"),
    ]

    DEFAULT_CSS = """
    #workspace { height: 1fr; }
    #task-sidebar { width: 34; height: 1fr; margin-right: 2; }
    #task-list { width: 100%; height: 1fr; }
    #details { width: 1fr; height: 1fr; }
    #details > ContentSwitcher > TabPane { padding: 0; }
    #task-run-content { height: 1fr; }
    #task-title { text-style: bold; margin-bottom: 1; }
    #profile-detail { color: $text-muted; margin-bottom: 1; }
    #task-toolbar { height: auto; margin-bottom: 1; }
    #task-toolbar Button { margin-right: 1; }
    #automation-controls { height: auto; }
    #actions { height: auto; margin-bottom: 1; }
    #actions Button { width: 1fr; min-width: 8; margin-right: 1; }
    #status { height: 2; margin-bottom: 1; overflow-y: auto; }
    #activity { height: 1fr; min-height: 5; border: solid $border; }
    OptionList, RichLog { scrollbar-gutter: stable; }
    TasksPage.compact #workspace { layout: vertical; overflow-y: auto; }
    TasksPage.compact #details, TasksPage.compact #task-run-content { height: auto; }
    TasksPage.compact #activity { height: 8; }
    TasksPage.compact #task-title, TasksPage.compact #actions { margin-bottom: 0; }
    TasksPage.compact #task-sidebar {
        width: 100%; height: auto; margin: 0 0 1 0;
    }
    TasksPage.compact #task-list { height: 5; }
    """

    def __init__(
        self,
        model: AppModel,
        controls_factory: ControlsFactory | None = None,
        *,
        schedules: list[Schedule] | None = None,
    ):
        super().__init__("Tasks", id="tasks_tab")
        self.model = model
        self.controls_factory = controls_factory
        self.schedules = schedules
        self.selected_task_id: str | None = next(iter(model.tasks), None)
        self.busy = False
        self._action_worker: Worker | None = None
        self._editor_finished = False
        self.status_by_task: dict[str, str] = {}
        self.results_by_task: dict[str, ClaimResult] = {}

    def compose(self) -> ComposeResult:
        with Horizontal(id="workspace"):
            with VerticalScroll(id="task-sidebar", can_focus=False):
                with ActionRow(id="task-toolbar"):
                    yield Button("Add task", variant="primary", id="add-task")
                yield OptionList(
                    *(Option(Text(t.name), id=t.id) for t in self.model.tasks.values()),
                    id="task-list",
                )
            with TabbedContent(id="details", initial="task-run-pane"):
                with (
                    TabPane("Run", id="task-run-pane"),
                    VerticalScroll(id="task-run-content", can_focus=False),
                ):
                    yield Static(id="task-title", markup=False)
                    with ActionRow(id="actions"):
                        yield Button("Run now", variant="primary", id="run")
                        yield Button("Log in", id="login")
                        yield Button("Cancel", id="cancel", disabled=True)
                    yield Static(
                        "Select a task to get started.", id="status", markup=False
                    )
                    yield Static(id="profile-detail", markup=False)
                    yield Container(id="automation-controls")
                    yield RichLog(id="activity", wrap=True, markup=False)
                yield TabPane("Edit", id="task-edit-pane")

    def on_mount(self) -> None:
        self.set_class(self.app.size.width < 78, "compact")
        self.show_task()
        self.refresh_controls()

    @work(group="automation-controls", exclusive=True)
    async def refresh_controls(self) -> None:
        """Mount an optional widget for the selected automation, if supplied."""
        container = self.query_one("#automation-controls", Container)
        await container.remove_children()
        task_id = self.selected_task_id
        task = self.model.tasks.get(task_id) if task_id is not None else None
        if task is None or self.controls_factory is None:
            return
        controls = self.controls_factory(
            self.model.automations[task.automation_id],
            partial(self.controls_changed, task.automation_id),
        )
        if controls is not None:
            await container.mount(controls)

    def controls_changed(self, automation_id: str) -> None:
        """Discard stale results only for the automation whose settings changed."""
        for task in self.model.tasks.values():
            if task.automation_id == automation_id:
                self.status_by_task.pop(task.id, None)
                self.results_by_task.pop(task.id, None)
        self.show_task()
        self.report("Options updated. Run now to try them.")

    def on_resize(self, event: Resize) -> None:
        """Stack the list above details when two columns would crowd the buttons."""
        self.set_class(event.size.width < 78, "compact")

    def show_task(self) -> None:
        """Refresh task details while keeping the empty selection explicit."""
        task_id = self.selected_task_id
        task = self.model.tasks.get(task_id) if task_id is not None else None
        if task is None:
            self.query_one("#task-title", Static).update("No tasks yet")
            self.query_one("#profile-detail", Static).update(
                "Choose Add task to configure an automation. Create a profile in Profiles first if needed."
            )
            message = "No task selected."
            needs_login = False
        else:
            profile = self.model.profiles[task.profile_id]
            self.query_one("#task-title", Static).update(task.name)
            self.query_one("#profile-detail", Static).update(
                f"Profile: {profile.name}\nData directory: {profile.data_dir}\n"
                f"Chrome profile: {profile.directory}"
            )
            message = self.status_by_task.get(
                task.id, "Ready. Run a claim or start login."
            )
            needs_login = (
                self.results_by_task.get(task.id) == ClaimResult.LOGIN_REQUIRED
            )
        self.query_one("#status", Static).update(message)
        self.query_one("#login", Button).variant = (
            "primary" if needs_login else "default"
        )
        self.set_busy(self.busy)

    def profile_changed(self, profile_id: str, storage_changed: bool) -> None:
        """Refresh labels and discard results obtained with different storage."""
        if storage_changed:
            for task in self.model.tasks.values():
                if task.profile_id == profile_id:
                    self.status_by_task.pop(task.id, None)
                    self.results_by_task.pop(task.id, None)
        self.show_task()

    def set_busy(self, busy: bool) -> None:
        self.busy = busy
        if not busy:
            self._action_worker = None
        for selector in ("#run", "#login", "#task-list"):
            self.query_one(selector).disabled = busy or self.selected_task_id is None
        self.query_one("#cancel", Button).disabled = not busy
        self.query_one("#add-task", Button).disabled = busy
        tabs = self.query_one("#details", TabbedContent)
        if busy:
            tabs.disable_tab("task-edit-pane")
        else:
            tabs.enable_tab("task-edit-pane")
        self.query_one("#automation-controls").disabled = busy
        self.refresh_bindings()

    def check_action(self, action: str, parameters: tuple[object, ...]) -> bool | None:
        if action == "cancel_run":
            worker = self._action_worker
            return self.busy and worker is not None and not worker.is_cancelled
        return super().check_action(action, parameters)

    async def action_cancel_run(self) -> str | None:
        """Cancel once and keep the run blocked until browser cleanup finishes."""
        worker = self._action_worker
        if not self.busy or worker is None:
            return None
        # Quit can arrive during cancellation. Wait for the same cleanup
        # without injecting a second cancellation into the browser teardown.
        if not worker.is_cancelled:
            worker.cancel()
            self.query_one("#cancel", Button).disabled = True
            self.refresh_bindings()
            self.report("Cancelling…")
        try:
            problem = await worker.wait()
        except WorkerCancelled:
            # A worker cancelled before its body starts cannot run its finally.
            if self.busy:
                self.report("Cancelled. You can try again.")
                self.set_busy(False)
            return None
        return problem if isinstance(problem, str) else None

    def report(self, message: str) -> None:
        self.query_one("#status", Static).update(message)
        task_id = self.selected_task_id
        task = self.model.tasks.get(task_id) if task_id is not None else None
        if task:
            self.status_by_task[task.id] = message
        self.query_one("#activity", RichLog).write(
            f"{task.name}: {message}" if task else message
        )

    @on(OptionList.OptionHighlighted, "#task-list")
    async def select_task(self, event: OptionList.OptionHighlighted) -> None:
        event.stop()
        # Rebuilding options emits intermediate highlights. Only follow the
        # latest selection, so saving a new task does not jump back to row one.
        if event.option_index != event.option_list.highlighted:
            return
        if self.selected_task_id == event.option.id:
            return
        self.selected_task_id = event.option.id
        self.show_task()
        self.refresh_controls()
        if self.query_one("#details", TabbedContent).active == "task-edit-pane":
            await self.mount_selected_editor()

    def task_saved(self, task: Task | None) -> None:
        """Refresh selection after the editor changes the shared in-memory model."""
        if task is None:
            return
        options = self.query_one("#task-list", OptionList)
        options.clear_options()
        options.add_options(
            Option(Text(t.name), id=t.id) for t in self.model.tasks.values()
        )
        options.highlighted = list(self.model.tasks).index(task.id)
        self.selected_task_id = task.id
        self.status_by_task.pop(task.id, None)
        self.results_by_task.pop(task.id, None)
        self.show_task()
        self.report("Task updated.")
        self.refresh_controls()

    async def mount_editor(
        self, task: Task | None, *, profile_id: str | None = None
    ) -> None:
        pane = self.query_one("#task-edit-pane", TabPane)
        async with self.batch():
            await pane.remove_children()
            await pane.mount(
                TaskEditor(
                    self.model,
                    task,
                    profile_id=profile_id,
                    schedules=self.schedules,
                    on_finish=self.finish_editor,
                )
            )
        self._editor_finished = False

    async def mount_selected_editor(self) -> None:
        task_id = self.selected_task_id
        task = self.model.tasks.get(task_id) if task_id is not None else None
        await self.mount_editor(task)

    async def add_task(self, *, profile_id: str | None = None) -> None:
        """Open an inline creation form, optionally preselecting a profile."""
        await self.mount_editor(None, profile_id=profile_id)
        self.query_one("#details", TabbedContent).active = "task-edit-pane"

    async def finish_editor(self, task: Task | None) -> None:
        self._editor_finished = True
        self.task_saved(task)
        # Move focus out of the editor so Textual cannot reactivate its pane.
        self.query_one("#add-task", Button).focus()
        self.query_one("#details", TabbedContent).active = "task-run-pane"

    @on(TabbedContent.TabActivated, "#details")
    async def open_edit_tab(self, event: TabbedContent.TabActivated) -> None:
        if (
            event.pane.id != "task-edit-pane"
            or event.tabbed_content.active != event.pane.id
        ):
            return
        editor = event.pane.query(TaskEditor).first() if event.pane.children else None
        if (
            self._editor_finished
            or editor is None
            or (
                editor.editing_task is not None
                and editor.editing_task.id != self.selected_task_id
            )
        ):
            await self.mount_selected_editor()
        event.pane.query_one("#task-name").focus()

    @on(Button.Pressed, "#add-task")
    async def open_add_form(self, event: Button.Pressed) -> None:
        event.stop()
        if not self.busy:
            await self.add_task()

    @on(Button.Pressed, "#cancel")
    async def cancel_run(self, event: Button.Pressed) -> None:
        event.stop()
        await self.action_cancel_run()

    @on(Button.Pressed, "#run, #login")
    def start_run(self, event: Button.Pressed) -> None:
        event.stop()
        task_id = self.selected_task_id
        if not self.busy and task_id is not None:
            # Set busy before starting the worker so rapid clicks cannot overlap jobs.
            self.set_busy(True)
            self._action_worker = (
                self.run_login(task_id)
                if event.button.id == "login"
                else self.run_claim(task_id)
            )
            self.query_one("#cancel", Button).focus()
            self.refresh_bindings()

    @work(group="task-action", exclusive=True)
    async def run_claim(self, task_id: str) -> str | None:
        return await self.run_task_action(self.claim_task(task_id))

    @work(group="task-action", exclusive=True)
    async def run_login(self, task_id: str) -> str | None:
        return await self.run_task_action(self.login_task(task_id))

    async def claim_task(self, task_id: str) -> ClaimResult:
        self.report("Attempting a claim…")
        result = await self.model.claim(task_id)
        self.results_by_task[task_id] = result
        messages = {
            ClaimResult.SUCCESS: "Reward claimed.",
            ClaimResult.ALREADY_CLAIMED: "Reward already claimed.",
            ClaimResult.LOGIN_REQUIRED: "Login required. Choose Log in to continue.",
        }
        self.report(messages[result])
        self.show_task()
        return result

    async def login_task(self, task_id: str) -> None:
        task = self.model.tasks[task_id]
        minutes = self.model.automations[task.automation_id].login_timeout_minutes
        message = "Sign in and close the browser to finish."
        if minutes is not None:
            message = f"Sign in and close the browser within {minutes} minutes."
        self.report(message)
        await self.model.login(task_id)
        self.results_by_task.pop(task_id, None)
        self.report("Login completed. Choose Run now to claim.")
        self.show_task()

    async def run_task_action(
        self, action: Awaitable[ClaimResult | None]
    ) -> str | None:
        """Handle progress cleanup consistently for either worker."""
        focus_login = False
        try:
            result = await action
            # Keep focus on the current tab if the user moved away during a run.
            focus_login = (
                result is ClaimResult.LOGIN_REQUIRED
                and self.display
                and self.screen is self.app.screen
                and self.app.focused in (None, self.query_one("#cancel", Button))
            )
        except asyncio.CancelledError:
            self.report("Cancelled. You can try again.")
            raise
        except AutomationCleanupTimeout as error:
            self.report(str(error))
            return str(error)
        except Exception as error:  # noqa: BLE001
            # This UI boundary must show action failures without killing the app.
            self.log.error(error)
            self.report(f"Could not complete the action: {error}")
        finally:
            self.set_busy(False)
        if focus_login:
            self.query_one("#login", Button).focus()
        return None
