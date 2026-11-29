"""Register feature commands and launch the workspace by default."""

import argparse
from collections.abc import Callable
from pathlib import Path

from tomlkit.exceptions import TOMLKitError

from endfield_helper.config import Config
from endfield_helper.config.document import ConfigDocument
from endfield_helper.schedules.cli import (
    register_commands as register_schedule_commands,
)
from endfield_helper.tasks.cli import register_commands as register_task_commands


def main(
    *,
    workspace_handler: Callable[[Path | None], int] | None = None,
) -> int:
    """Dispatch to the command handler selected by argparse."""
    parser = argparse.ArgumentParser(description="Open or run the Endfield workspace.")
    parser.add_argument("--config", type=Path, help="Path to the workspace TOML file.")

    def dispatch_workspace(
        args: argparse.Namespace, parser: argparse.ArgumentParser
    ) -> int:
        try:
            return (workspace_handler or open_workspace)(args.config)
        except (OSError, ValueError, TOMLKitError) as error:
            parser.error(f"Could not open workspace: {error}")

    parser.set_defaults(handler=dispatch_workspace)
    commands = parser.add_subparsers()
    register_task_commands(commands)
    register_schedule_commands(commands)
    args = parser.parse_args()
    return args.handler(args, parser)


def open_workspace(config_path: Path | None) -> int:
    """Load the chosen workspace and start Textual."""
    document = ConfigDocument(config_path) if config_path is not None else None
    config = document.config if document is not None else Config.default()
    from endfield_helper.ui.app import run_tui

    run_tui(config, document)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
