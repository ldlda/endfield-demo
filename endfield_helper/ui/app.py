"""Application shell: assemble pages around a shared model."""

from typing import ClassVar

from textual import on, work
from textual.app import App, ComposeResult
from textual.binding import BindingType
from textual.theme import Theme
from textual.widgets import Footer, Header, Switch, TabbedContent
from tomlkit.exceptions import TOMLKitError

from endfield_helper.app.model import AppModel
from endfield_helper.app.runtime import build_model
from endfield_helper.config import Config
from endfield_helper.config.document import ConfigDocument
from endfield_helper.profiles.page import ProfilesPage
from endfield_helper.reporting.textual import LogPage, workspace_reporter
from endfield_helper.schedules.page import SchedulePage
from endfield_helper.tasks.page import TasksPage
from endfield_helper.ui.components.mock_controls import mock_controls_for
from endfield_helper.ui.config_prompt import ConfigChoice, ConfigPrompt
from endfield_helper.ui.pages import (
    AboutPage,
    InfoPage,
    SettingsPage,
)


class MyApp(App):
    """Provide shared dependencies; pages own their own interactions."""

    TITLE = "Endfield Helper"
    SUB_TITLE = "Workspace"
    BINDINGS: ClassVar[list[BindingType]] = [
        ("q", "quit", "Quit"),
        ("ctrl+s", "save_config", "Save"),
    ]
    CSS = "#workspace-tabs > ContentSwitcher > TabPane { padding: 1 2; }"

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
        if model is not None:
            self.model = model
        else:
            self.model = build_model(self.config, workspace_reporter(self))
        self._initial_config = (
            self.config.model_dump(mode="json") if document is None else None
        )
        configured_theme = self.config.ui.theme
        if configured_theme is not None and configured_theme in self.available_themes:
            self.theme = configured_theme
        self._last_theme = self.theme
        self._quitting = False

    def on_mount(self) -> None:
        self.theme_changed_signal.subscribe(self, self._record_theme, immediate=True)

    def _record_theme(self, theme: Theme) -> None:
        """Mark user theme changes dirty without recording the startup theme."""
        if theme.name == self.theme and theme.name != self._last_theme:
            self._last_theme = theme.name
            self.config.ui.theme = theme.name

    def action_save_config(self) -> None:
        """Prompt only when there are edits that can be written."""
        if isinstance(self.screen, ConfigPrompt):
            return
        if self.document is None:
            self.notify(
                "This workspace is in memory. Open a TOML file with --config to save edits.",
                severity="warning",
            )
            return
        if self.document.dirty and self.query_one("#confirm-save", Switch).value:
            self.push_screen(
                ConfigPrompt(self.document.path, quitting=False), self._finish_save
            )
            return
        self._save_config()

    def _finish_save(self, choice: ConfigChoice | None) -> None:
        if choice == "save":
            self._save_config()

    def _save_config(self) -> bool:
        """Write workspace edits and report whether it is safe to quit."""
        if self.document is None:
            return False
        try:
            changed = self.document.save()
        except (OSError, ValueError, TOMLKitError) as error:
            self.notify(str(error), title="Could not save", severity="error")
            return False
        self.notify("Configuration saved." if changed else "No changes to save.")
        return True

    async def action_quit(self) -> None:
        """Ask before discarding edits, including in an in-memory workspace."""
        if self._quitting or isinstance(self.screen, ConfigPrompt):
            return
        document = self.document
        dirty = (
            document.dirty
            if document is not None
            else self.config.model_dump(mode="json") != self._initial_config
        )
        if not dirty:
            self._quit_workspace()
            return
        self.push_screen(
            ConfigPrompt(
                document.path if document is not None else None, quitting=True
            ),
            self._finish_quit,
        )

    def _finish_quit(self, choice: ConfigChoice | None) -> None:
        if choice == "discard" or (choice == "save" and self._save_config()):
            self._quit_workspace()

    @work
    async def _quit_workspace(self) -> None:
        """Keep rendering feedback while the active browser action unwinds."""
        if self._quitting:
            return
        self._quitting = True
        try:
            tasks = self.query_one(TasksPage)
            if tasks.busy:
                self.notify("Closing the active browser action…", title="Quitting")
                problem = await tasks.action_cancel_run()
                if problem is not None:
                    self.notify(
                        f"{problem} Quit again to close the workspace.",
                        title="Browser shutdown stalled",
                        severity="error",
                        timeout=15,
                    )
                    return
            self.exit()
        finally:
            self._quitting = False

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        yield Footer()
        config_path = self.document.path if self.document is not None else None
        with TabbedContent(initial="tasks_tab", id="workspace-tabs"):
            yield TasksPage(
                self.model,
                controls_factory=mock_controls_for,
                schedules=self.config.schedules,
            )
            yield ProfilesPage(self.model)
            yield InfoPage(self.config, config_path=config_path)
            yield SettingsPage()
            yield SchedulePage(self.config, config_path=config_path)
            yield LogPage()
            yield AboutPage()

    @on(ProfilesPage.CreateTask)
    async def create_profile_task(self, event: ProfilesPage.CreateTask) -> None:
        """Open task creation in Tasks with the originating profile selected."""
        event.stop()
        tasks_page = self.query_one(TasksPage)
        if tasks_page.busy:
            self.notify(
                "Finish or cancel the running task before creating another.",
                severity="warning",
            )
            return

        self.query_one(TabbedContent).active = "tasks_tab"
        await tasks_page.add_task(profile_id=event.profile_id)

    @on(ProfilesPage.Changed)
    def profile_changed(self, event: ProfilesPage.Changed) -> None:
        """Route identity changes; each page still owns its presentation."""
        self.query_one(TasksPage).profile_changed(
            event.profile_id, event.storage_changed
        )
        event.stop()


def run_tui(config: Config, document: ConfigDocument | None) -> None:
    """Launch the workspace with real and mock automations."""

    app = MyApp(config=config, document=document)
    app.run()


if __name__ == "__main__":
    from endfield_helper.cli import main

    raise SystemExit(main())
