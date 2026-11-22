"""Application shell: assemble pages around a shared model."""

from collections.abc import Callable
from typing import ClassVar

from textual import on
from textual.app import App, ComposeResult
from textual.binding import BindingType
from textual.widgets import Footer, Header, TabbedContent
from tomlkit.exceptions import TOMLKitError

from endfield_helper.app.model import AppModel
from endfield_helper.app.runtime import build_model
from endfield_helper.automations.mock import demo_model
from endfield_helper.config import Config
from endfield_helper.config.document import ConfigDocument
from endfield_helper.profiles.page import ProfilesPage
from endfield_helper.schedules.page import SchedulePage
from endfield_helper.tasks.editor import TaskEditor
from endfield_helper.tasks.model import Task
from endfield_helper.tasks.page import TasksPage
from endfield_helper.ui.components.mock_controls import mock_controls_for
from endfield_helper.ui.pages import (
    AboutPage,
    InfoPage,
    SettingsPage,
)


class MyApp(App):
    """Provide shared dependencies; pages own their own interactions."""

    TITLE = "Endfield Helper"
    SUB_TITLE = "Mock workspace"
    BINDINGS: ClassVar[list[BindingType]] = [
        ("q", "quit", "Quit"),
        ("ctrl+s", "save_config", "Save"),
    ]
    CSS = "TabPane { padding: 1 2; }"

    def __init__(
        self,
        config: Config | None = None,
        model: AppModel | None = None,
        *,
        document: ConfigDocument | None = None,
        **kwargs,
    ):
        super().__init__(**kwargs)
        self.document = document
        self.config = (
            document.config
            if document
            else (config if config is not None else Config.default())
        )
        self.model = model if model is not None else demo_model(self.config)

    def action_save_config(self) -> None:
        """Save workspace settings on request and surface conflicts in the TUI."""
        if self.document is None:
            self.notify(
                "Open a TOML file with --config to save edits.", severity="warning"
            )
            return
        try:
            changed = self.document.save()
        except (OSError, ValueError, TOMLKitError) as error:
            self.notify(str(error), title="Could not save", severity="error")
            return
        self.notify("Configuration saved." if changed else "No changes to save.")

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


def run_tui(config: Config, document: ConfigDocument | None) -> None:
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

    app = MyApp(config=config, model=build_model(config, report), document=document)
    app.sub_title = "Workspace"
    app.run()


if __name__ == "__main__":
    from endfield_helper.cli import main

    raise SystemExit(main())
