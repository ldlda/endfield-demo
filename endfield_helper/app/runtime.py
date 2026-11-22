"""Compose configured workspaces for the CLI and the TUI."""

from endfield_helper.app.model import AppModel
from endfield_helper.automations.endfield import EndfieldAutomation
from endfield_helper.automations.endfield.reporting import Report
from endfield_helper.automations.mock import MockAutomation
from endfield_helper.config import Config


def build_model(config: Config, report: Report) -> AppModel:
    """Use the same configured automation IDs in every frontend."""
    return AppModel(
        config.profiles,
        config.tasks,
        {"endfield": EndfieldAutomation(report), "mock": MockAutomation()},
    )
