"""TOML configuration records; parsing does not launch browsers or register tasks."""

from pathlib import Path
from typing import Self

import tomlkit
from pydantic import BaseModel, ConfigDict, Field, model_validator

from endfield_helper.app.indexing import index_workspace
from endfield_helper.config.ui import UISettings
from endfield_helper.profiles.model import Profile
from endfield_helper.schedules.model import Schedule
from endfield_helper.tasks.model import Task


class Config(BaseModel):
    """Saved identities, runnable tasks, and optional daily schedules.

    Relative profile data paths are interpreted relative to the config file's
    parent when loaded with load(). Parsing a string alone preserves its paths.
    """

    model_config = ConfigDict(extra="forbid")

    profiles: list[Profile] = Field(default_factory=list)
    tasks: list[Task] = Field(default_factory=list)
    schedules: list[Schedule] = Field(default_factory=list)
    ui: UISettings = Field(default_factory=UISettings)

    @model_validator(mode="after")
    def validate_references(self) -> Self:
        """Reject ambiguous IDs and dangling links before the UI uses them."""
        index_workspace(self.profiles, self.tasks, self.schedules)
        return self

    @classmethod
    def default(cls) -> Self:
        """Return a sample mock workspace, with no schedule selected."""
        return cls(
            profiles=[Profile.default()],
            tasks=[
                Task(
                    id="endfield-default",
                    name="Endfield — Default Profile",
                    automation_id="endfield",
                    profile_id="default",
                )
            ],
        )

    def as_toml(self) -> str:
        """Serialize paths and times as strings supported by TOML."""
        # TOML has no null: absence represents optional policies such as retry.
        return tomlkit.dumps(self.model_dump(mode="json", exclude_none=True))

    @classmethod
    def from_toml(cls, toml_string: str) -> Self:
        """Validate a configuration string without resolving relative paths."""
        return cls.model_validate(tomlkit.parse(toml_string))

    @classmethod
    def load(cls, path: Path | str) -> Self:
        """Load the chosen file; resolve data paths against its parent directory."""
        config_path = Path(path).resolve()
        config = cls.from_toml(config_path.read_text(encoding="utf-8"))
        config.resolve_profile_paths(config_path.parent)
        return config

    def resolve_profile_paths(self, parent: Path) -> None:
        """Anchor browser paths to the directory of the loaded config file."""
        for profile in self.profiles:
            profile.data_dir = (parent / profile.data_dir).resolve()
