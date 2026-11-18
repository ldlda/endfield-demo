"""Independent tab pages. Each page owns its widgets and event handlers."""

import asyncio

from textual import on, work
from textual.app import ComposeResult
from textual.containers import Horizontal, VerticalScroll
from textual.events import Resize
from textual.widgets import (
    Button,
    Label,
    Markdown,
    OptionList,
    RichLog,
    Select,
    Static,
    TabPane,
)
from textual.widgets.option_list import Option

from endfield_helper.config import Config
from endfield_helper.mocks import MockAutomation, MockScenario
from endfield_helper.tasks import AppModel, ClaimResult


class TasksPage(TabPane):
    """Own task selection, action workers, and the mock scenario controls.

    Workers belong to this page. Switching tabs leaves them running; removing
    the page or exiting the app cancels them through Textual's worker manager.
    """

    DEFAULT_CSS = """
    #workspace { height: 1fr; }
    #task-list { width: 34; max-width: 40%; height: 1fr; margin-right: 2; }
    #details { width: 1fr; height: 1fr; }
    #task-title { text-style: bold; margin-bottom: 1; }
    #profile-detail { color: $text-muted; margin-bottom: 1; }
    #scenario { width: 1fr; margin-bottom: 1; }
    #actions { height: auto; margin-bottom: 1; }
    #actions Button { width: 1fr; min-width: 8; margin-right: 1; }
    #status { height: 4; margin-bottom: 1; overflow-y: auto; }
    #activity { height: 1fr; min-height: 3; border: solid $border; }
    OptionList, RichLog { scrollbar-gutter: stable; }
    .notice { color: $text-muted; margin-bottom: 1; }
    TasksPage.compact #workspace { layout: vertical; overflow-y: auto; }
    TasksPage.compact #details { height: auto; overflow-y: hidden; }
    TasksPage.compact #activity { height: 8; }
    TasksPage.compact #task-title, TasksPage.compact #actions { margin-bottom: 0; }
    TasksPage.compact #task-list {
        width: 100%; max-width: 100%; height: 3; margin: 0 0 1 0;
    }
    """

    def __init__(self, model: AppModel):
        super().__init__("Tasks", id="tasks_tab")
        self.model = model
        self.selected_task_id: str | None = next(iter(model.tasks), None)
        self.busy = False
        self.status_by_task: dict[str, str] = {}
        self.results_by_task: dict[str, ClaimResult] = {}

    def compose(self) -> ComposeResult:
        yield Label(
            "Mock actions only. Nothing is saved or scheduled.",
            classes="notice",
        )
        with Horizontal(id="workspace"):
            yield OptionList(
                *(Option(t.name, id=t.id) for t in self.model.tasks.values()),
                id="task-list",
            )
            with VerticalScroll(id="details"):
                yield Static(id="task-title", markup=False)
                with Horizontal(id="actions"):
                    yield Button("Run now", variant="primary", id="run")
                    yield Button("Log in", id="login")
                    yield Button("Cancel", id="cancel", disabled=True)
                yield Static("Select a task to get started.", id="status", markup=False)
                yield Static(id="profile-detail", markup=False)
                yield Label("Mock scenario", id="scenario-label")
                yield Select(
                    [
                        ("Login required", MockScenario.LOGIN_REQUIRED),
                        ("Successful claim", MockScenario.SUCCESS),
                        ("Already claimed", MockScenario.ALREADY_CLAIMED),
                        ("Connection failure", MockScenario.CONNECTION_ERROR),
                    ],
                    value=MockScenario.LOGIN_REQUIRED,
                    allow_blank=False,
                    id="scenario",
                )
                yield RichLog(id="activity", wrap=True, markup=False)

    def on_mount(self) -> None:
        has_mocks = any(
            isinstance(a, MockAutomation) for a in self.model.automations.values()
        )
        self.query_one("#scenario").display = has_mocks
        self.query_one("#scenario-label").display = has_mocks
        self.show_task()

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
                "Add a task and its profile to the configuration to get started."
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

    def set_busy(self, busy: bool) -> None:
        self.busy = busy
        for selector in ("#run", "#login", "#scenario", "#task-list"):
            self.query_one(selector).disabled = busy or self.selected_task_id is None
        self.query_one("#cancel", Button).disabled = not busy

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
    def select_task(self, event: OptionList.OptionHighlighted) -> None:
        self.selected_task_id = event.option.id
        self.show_task()
        event.stop()

    @on(Select.Changed, "#scenario")
    def change_scenario(self, event: Select.Changed) -> None:
        # Scenario selection belongs only to this demo, not the automation interface.
        scenario = event.value
        if not isinstance(scenario, MockScenario):
            return
        for automation in self.model.automations.values():
            if isinstance(automation, MockAutomation):
                automation.reset(scenario)
        self.status_by_task.clear()
        self.results_by_task.clear()
        self.show_task()
        self.report("Scenario reset. Run now to try it.")
        event.stop()

    @on(Button.Pressed)
    def handle_action(self, event: Button.Pressed) -> None:
        if event.button.id not in {"run", "login", "cancel"}:
            return
        event.stop()
        task_id = self.selected_task_id
        if event.button.id == "cancel":
            self.workers.cancel_group(self, "task-action")
        elif (
            event.button.id in ("run", "login")
            and not self.busy
            and task_id is not None
        ):
            # Set busy before starting the worker so rapid clicks cannot overlap jobs.
            self.set_busy(True)
            self.perform_action(task_id, login=event.button.id == "login")

    @work(group="task-action", exclusive=True)
    async def perform_action(self, task_id: str, *, login: bool) -> None:
        """Keep the UI responsive; Textual cancels workers when the app exits."""
        try:
            if login:
                self.report("Simulating login… No browser will open.")
                await self.model.login(task_id)
                self.report("Login completed. Retrying the claim…")
            else:
                self.report("Attempting a claim…")
            result = await self.model.claim(task_id)
            self.results_by_task[task_id] = result
            messages = {
                ClaimResult.SUCCESS: "Reward claimed.",
                ClaimResult.ALREADY_CLAIMED: "Reward already claimed.",
                ClaimResult.LOGIN_REQUIRED: "Login required. Choose Log in to continue.",
            }
            self.report(messages[result])
            self.query_one("#login", Button).variant = (
                "primary" if result == ClaimResult.LOGIN_REQUIRED else "default"
            )
        except asyncio.CancelledError:
            self.report("Cancelled. You can try again.")
            raise
        except Exception as error:  # noqa: BLE001
            # This UI boundary must show action failures without killing the app.
            self.log.error(error)
            self.report(f"Could not complete the action: {error}")
        finally:
            self.set_busy(False)


class InfoPage(TabPane):
    """Display configuration without depending on the task page."""

    def __init__(self, config: Config):
        super().__init__("Info", id="info_tab")
        self.config = config

    def compose(self) -> ComposeResult:
        with VerticalScroll():
            yield Static(
                f"{len(self.config.profiles)} profiles · {len(self.config.tasks)} tasks · "
                f"{len(self.config.schedules)} configured schedules",
                markup=False,
            )
            for profile in self.config.profiles:
                yield Static(
                    f"\n{profile.name} · ID: {profile.id}\n"
                    f"Data directory: {profile.data_dir}\nChrome profile: {profile.directory}",
                    markup=False,
                )


class SettingsPage(TabPane):
    """Placeholder for configuration editing."""

    def __init__(self):
        super().__init__("Settings", id="settings_tab")

    def compose(self) -> ComposeResult:
        yield Label("Configuration editing will come after the task flow.")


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


class AboutPage(TabPane):
    """Own the tool's introductory content."""

    def __init__(self):
        super().__init__("About", id="about_tab")

    def compose(self) -> ComposeResult:
        yield Markdown(
            "# Endfield Helper\n\nA setup tool for browser sign-in jobs."
            "\n\nThis workspace uses in-memory mock actions."
        )
