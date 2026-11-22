"""Saved browser identities."""

from pathlib import Path
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, field_validator


class Profile(BaseModel):
    """A saved identity whose settings are interpreted by the automation.

    These are the browser settings Endfield needs today. The user-data root
    and the Chrome subprofile are distinct: changing either changes identity.
    """

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    data_dir: Path
    directory: str = Field(default="Default", min_length=1)

    @field_validator("data_dir", mode="before")
    @classmethod
    def nonempty_data_dir(cls, value: object) -> object:
        """An empty string must not silently become the current directory."""
        if isinstance(value, str) and not value.strip():
            raise ValueError("Choose a browser data directory")
        return value

    @field_validator("directory")
    @classmethod
    def nonempty_directory(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Choose a Chrome profile directory")
        return value

    @classmethod
    def default(cls) -> Self:
        """Describe the existing project browser identity for the mock demo."""
        return cls(
            id="default",
            name="Default Profile",
            data_dir=Path("chrome-data-dir"),
            directory="Default",
        )
