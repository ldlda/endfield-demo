"""Application shell: assemble pages around a shared model."""

from collections.abc import Callable
from typing import ClassVar

from textual import on
from textual.app import App, ComposeResult
from textual.binding import BindingType
from textual.widgets import Footer, Header, TabbedContent

from endfield_helper.automations.endfield import EndfieldAutomation
from endfield_helper.automations.mock import MockAutomation, demo_model
from endfield_helper.config import Config
from endfield_helper.tasks import AppModel
from endfield_helper.ui.components.mock_controls import mock_controls_for
from endfield_helper.ui.pages import (
    AboutPage,
    InfoPage,
    ProfilesPage,
    SchedulePage,
    SettingsPage,
    TasksPage,
)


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

    config = Config.default()
    model = AppModel(
        config.profiles,
        config.tasks,
        {"endfield": EndfieldAutomation(report), "mock": MockAutomation()},
    )
    app = MyApp(config=config, model=model)
    app.sub_title = "Workspace"
    app.run()


if __name__ == "__main__":
    main()
