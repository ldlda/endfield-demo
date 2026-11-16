"""Application shell: assemble pages around a shared model."""

from typing import ClassVar

from textual.app import App, ComposeResult
from textual.binding import BindingType
from textual.widgets import Footer, Header, TabbedContent

from endfield_helper.config import Config
from endfield_helper.mocks import demo_model
from endfield_helper.pages import (
    AboutPage,
    InfoPage,
    SchedulePage,
    SettingsPage,
    TasksPage,
)
from endfield_helper.tasks import AppModel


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
        yield Header()
        yield Footer()
        with TabbedContent(initial="tasks_tab"):
            yield TasksPage(self.model)
            yield InfoPage(self.config)
            yield SettingsPage()
            yield SchedulePage(self.config)
            yield AboutPage()


def main() -> None:
    """Launch the mock setup workspace."""
    MyApp().run()


if __name__ == "__main__":
    main()
