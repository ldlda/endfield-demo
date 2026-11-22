"""Configured tasks and their stable IDs."""

from pydantic import BaseModel, ConfigDict, Field


class Task(BaseModel):
    """One reusable automation configured to run with one saved identity."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    automation_id: str = Field(min_length=1)
    profile_id: str = Field(min_length=1)
