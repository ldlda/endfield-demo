"""Application shell: assemble pages around a shared model."""

import argparse
from collections.abc import Callable
from pathlib import Path
from typing import ClassVar

from textual import on
from textual.app import App, ComposeResult
from textual.binding import BindingType
from textual.widgets import Footer, Header, TabbedContent
from tomlkit.exceptions import TOMLKitError

from endfield_helper.automations.endfield import EndfieldAutomation
from endfield_helper.automations.mock import MockAutomation, demo_model
from endfield_helper.config import Config
from endfield_helper.tasks import AppModel, Task
from endfield_helper.ui.components.mock_controls import mock_controls_for
from endfield_helper.ui.pages import (
    AboutPage,
    InfoPage,
    ProfilesPage,
    SchedulePage,
    SettingsPage,
    TasksPage,
)
from endfield_helper.ui.screens.task_editor import TaskEditor


class MyApp(App):
    """Provide shared dependencies; pages own their own interactions."""

    TITLE = "Endfield Helper"
    SUB_TITLE = "Mock workspace"
    BINDINGS: ClassVar[list[BindingType]] = [("q", "quit", "Quit")]
    CSS = "TabPane { padding: 1 2; }"

    def __init__(
        self, config: Config | None = None, model: AppModel | None = None, **kwargs
    ):
        super().__init__(**kwargs)
        self.config = config if config is not None else Config.default()
        self.model = model if model is not None else demo_model(self.config)

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        yield Footer()
        with TabbedContent(initial="tasks_tab"):
            yield TasksPage(self.model, controls_factory=mock_controls_for)
            yield ProfilesPage(self.model)
            yield InfoPage(self.config)
            yield SettingsPage()
            yield SchedulePage(self.config)
            yield AboutPage()

    @on(ProfilesPage.CreateTask)
    def create_profile_task(self, event: ProfilesPage.CreateTask) -> None:
        """Keep Profiles open on cancel and show the new task after save."""
        event.stop()
        tasks_page = self.query_one(TasksPage)
        if tasks_page.busy:
            self.notify(
                "Finish or cancel the running task before creating another.",
                severity="warning",
            )
            return

        def show_saved(task: Task | None) -> None:
            if task is not None:
                self.query_one(TabbedContent).active = "tasks_tab"
                tasks_page.task_saved(task)

        self.push_screen(
            TaskEditor(self.model, profile_id=event.profile_id), show_saved
        )

    @on(ProfilesPage.Changed)
    def profile_changed(self, event: ProfilesPage.Changed) -> None:
        """Route identity changes; each page still owns its presentation."""
        self.query_one(TasksPage).profile_changed(
            event.profile_id, event.storage_changed
        )
        event.stop()


def main() -> None:
    """Launch the workspace with real and mock automations."""

    async def report(
        message: str,
        *,
        title: str,
        on_clicked: Callable[[], object] | None = None,
    ) -> None:
        # The TUI records messages in its developer log. Task status comes from
        # the action result, and the log doesn't offer clickable actions.
        app.log.info(f"{title}: {message}")

    parser = argparse.ArgumentParser(description="Open the Endfield Helper workspace.")
    parser.add_argument(
        "--config",
        type=Path,
        help="Load profiles, tasks, and schedules from a TOML file.",
    )
    args = parser.parse_args()

    try:
        config = Config.default() if args.config is None else Config.load(args.config)
        model = AppModel(
            config.profiles,
            config.tasks,
            {"endfield": EndfieldAutomation(report), "mock": MockAutomation()},
        )
    except (OSError, ValueError, TOMLKitError) as error:
        parser.error(f"Could not load configuration {args.config}: {error}")

    app = MyApp(config=config, model=model)
    app.sub_title = "Workspace"
    app.run()


if __name__ == "__main__":
    main()
