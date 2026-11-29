"""Saved appearance settings for the workspace."""

from pydantic import BaseModel, ConfigDict


class UISettings(BaseModel):
    """Values consumed by the Textual frontend."""

    model_config = ConfigDict(extra="forbid")
    theme: str | None = None
