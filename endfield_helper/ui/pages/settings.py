"""Workspace UI preferences."""

from textual import on
from textual.app import ComposeResult
from textual.containers import Horizontal
from textual.theme import Theme
from textual.widgets import (
    Label,
    Select,
    Switch,
    TabbedContent,
    TabPane,
)


class SettingsPage(TabPane):
    """Expose workspace UI preferences."""

    DEFAULT_CSS = """
    SettingsPage Horizontal { height: auto; align-vertical: middle; }
    #ui-theme { margin-bottom: 1; }
    """

    def __init__(self):
        super().__init__("Settings", id="settings_tab")

    def compose(self) -> ComposeResult:
        with TabbedContent(), TabPane("UI", id="settings-ui"):
            yield Label("Theme")
            yield Select(
                [(name, name) for name in sorted(self.app.available_themes)],
                value=self.app.theme,
                allow_blank=False,
                id="ui-theme",
            )
            with Horizontal():
                yield Switch(True, id="confirm-save")
                yield Label("Confirm Ctrl+S saves for this session")

    def on_mount(self) -> None:
        self.app.theme_changed_signal.subscribe(self, self.sync_theme)

    def sync_theme(self, theme: Theme) -> None:
        picker = self.query_one("#ui-theme", Select)
        if theme.name == self.app.theme and picker.value != theme.name:
            picker.value = theme.name

    @on(Select.Changed, "#ui-theme")
    def choose_theme(self, event: Select.Changed) -> None:
        if isinstance(event.value, str) and event.value != self.app.theme:
            self.app.theme = event.value
