"""Profile settings form; saving metadata never changes browser files."""

from pathlib import Path
from typing import ClassVar
from uuid import uuid4

from textual import on
from textual.app import ComposeResult
from textual.binding import BindingType
from textual.containers import Horizontal, VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import Button, Input, Label, Static

from endfield_helper.app.model import AppModel
from endfield_helper.profiles.model import Profile


class ProfileEditor(ModalScreen[Profile | None]):
    """Create or replace profile settings while preserving an existing ID."""

    BINDINGS: ClassVar[list[BindingType]] = [("escape", "cancel", "Cancel")]
    DEFAULT_CSS = """
    ProfileEditor { align: center middle; }
    #profile-form {
        width: 68; max-width: 100%; height: auto; max-height: 100%;
        padding: 1 2; border: solid $accent; background: $surface;
    }
    #profile-form-title { text-style: bold; margin-bottom: 1; }
    #profile-form Input { margin-bottom: 1; }
    #profile-storage-note { height: auto; color: $text-muted; margin-bottom: 1; }
    #profile-form-error { min-height: 2; height: auto; color: $error; }
    #profile-form-actions { height: auto; }
    #profile-form-actions Button { width: 1fr; margin-right: 1; }
    """

    def __init__(self, model: AppModel, profile: Profile | None = None) -> None:
        super().__init__()
        self.model = model
        self.editing_profile = profile

    def compose(self) -> ComposeResult:
        profile = self.editing_profile
        with VerticalScroll(id="profile-form"):
            yield Static(
                "Edit profile" if profile else "Add profile", id="profile-form-title"
            )
            yield Label("Name")
            yield Input(value=profile.name if profile else "", id="profile-name")
            yield Label("Browser data directory")
            yield Input(
                value=str(profile.data_dir) if profile else "",
                placeholder="e.g. browser-data/main",
                id="profile-data-dir",
            )
            yield Label("Chrome profile directory")
            yield Input(
                value=profile.directory if profile else "Default",
                id="profile-directory",
            )
            yield Static(
                "Changing a browser path selects different login data. "
                "Saving this form does not create, copy, or move browser files.",
                id="profile-storage-note",
                markup=False,
            )
            yield Static("", id="profile-form-error", markup=False)
            with Horizontal(id="profile-form-actions"):
                yield Button("Cancel", id="cancel-profile")
                yield Button("Save profile", variant="primary", id="save-profile")

    def on_mount(self) -> None:
        self.query_one("#profile-name", Input).focus()

    def action_cancel(self) -> None:
        self.dismiss(None)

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
        self.dismiss(profile)
