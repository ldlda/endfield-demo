"""Profile settings form; saving metadata never changes browser files."""

from collections.abc import Callable
from pathlib import Path
from typing import ClassVar, Final
from uuid import uuid4

from textual import on
from textual.app import ComposeResult
from textual.binding import BindingType
from textual.containers import Horizontal, VerticalScroll
from textual.widgets import Button, Input, Label, Static

from endfield_helper.app.model import AppModel
from endfield_helper.profiles.model import Profile


class ProfileEditor(VerticalScroll):
    """Create or replace profile settings while preserving an existing ID."""

    BINDINGS: ClassVar[list[BindingType]] = [("escape", "cancel", "Cancel")]
    DEFAULT_CSS = """
    ProfileEditor { height: auto; }
    #profile-form-title { text-style: bold; margin-bottom: 1; }
    ProfileEditor Input { margin-bottom: 1; }
    #profile-storage-note { height: auto; color: $text-muted; margin-bottom: 1; }
    #profile-form-error { height: auto; color: $error; }
    #profile-form-actions { height: auto; }
    #profile-form-actions Button { width: 1fr; margin-right: 1; }
    """

    def __init__(
        self,
        model: AppModel,
        on_finish: Callable[[Profile | None, Profile | None], None],
    ) -> None:
        super().__init__(can_focus=False)
        self.model: Final = model
        self.on_finish: Final = on_finish
        self.editing_profile: Profile | None = None

    def compose(self) -> ComposeResult:
        yield Static("Edit profile", id="profile-form-title")
        yield Label("Name")
        yield Input(id="profile-name")
        yield Label("Browser data directory")
        yield Input(
            placeholder="e.g. browser-data/main",
            id="profile-data-dir",
        )
        yield Label("Chrome profile directory")
        yield Input(
            id="profile-directory",
        )
        yield Static(
            "Changing the browser path selects different login data.",
            id="profile-storage-note",
            markup=False,
        )
        yield Static("", id="profile-form-error", markup=False)
        with Horizontal(id="profile-form-actions"):
            yield Button("Cancel", id="cancel-profile")
            yield Button("Apply", variant="primary", id="save-profile")

    def load_profile(self, profile: Profile | None) -> None:
        """Load the current record, or reset the form for a new profile."""
        self.editing_profile = profile
        self.query_one("#profile-form-title", Static).update(
            "Edit profile" if profile is not None else "Add profile"
        )
        self.query_one("#profile-name", Input).value = profile.name if profile else ""
        self.query_one("#profile-data-dir", Input).value = (
            str(profile.data_dir) if profile else ""
        )
        self.query_one("#profile-directory", Input).value = (
            profile.directory if profile else "Default"
        )
        self.query_one("#profile-storage-note").display = profile is not None
        self.query_one("#profile-form-error", Static).update("")

    def action_cancel(self) -> None:
        self.on_finish(None, self.editing_profile)

    @on(Button.Pressed, "#cancel-profile")
    def cancel(self, event: Button.Pressed) -> None:
        event.stop()
        self.action_cancel()

    @on(Button.Pressed, "#save-profile")
    def save(self, event: Button.Pressed) -> None:
        event.stop()
        values = {
            selector: self.query_one(selector, Input).value.strip()
            for selector in ("#profile-name", "#profile-data-dir", "#profile-directory")
        }
        error = self.query_one("#profile-form-error", Static)
        for selector, message in (
            ("#profile-name", "Enter a profile name."),
            ("#profile-data-dir", "Choose a browser data directory."),
            ("#profile-directory", "Choose a Chrome profile directory."),
        ):
            if not values[selector]:
                error.update(message)
                self.query_one(selector, Input).focus()
                return
        try:
            profile = Profile(
                id=self.editing_profile.id
                if self.editing_profile
                else f"profile-{uuid4().hex}",
                name=values["#profile-name"],
                data_dir=Path(values["#profile-data-dir"]),
                directory=values["#profile-directory"],
            )
            if self.editing_profile is None:
                self.model.create_profile(profile)
            else:
                self.model.update_profile(profile)
        except ValueError as exc:
            error.update(str(exc))
            return
        self.on_finish(profile, self.editing_profile)
