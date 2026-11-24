"""Register feature commands and launch the workspace by default."""

import argparse
from collections.abc import Callable
from pathlib import Path

from tomlkit.exceptions import TOMLKitError

from endfield_helper.config import Config
from endfield_helper.config.document import ConfigDocument
from endfield_helper.tasks.cli import register_commands as register_task_commands


def main(
    *,
    workspace_handler: Callable[[argparse.Namespace, argparse.ArgumentParser], int]
    | None = None,
) -> int:
    """Dispatch to the command handler selected by argparse."""
    parser = argparse.ArgumentParser(description="Open or run the Endfield workspace.")
    parser.add_argument("--config", type=Path, help="Path to the workspace TOML file.")
    parser.set_defaults(handler=workspace_handler or open_workspace)
    register_task_commands(parser.add_subparsers())
    args = parser.parse_args()
    return args.handler(args, parser)


def open_workspace(args: argparse.Namespace, parser: argparse.ArgumentParser) -> int:
    """Load the chosen workspace and start Textual."""
    try:
        document = ConfigDocument(args.config) if args.config is not None else None
        config = document.config if document is not None else Config.default()
        from endfield_helper.ui.app import run_tui

        run_tui(config, document)
    except (OSError, ValueError, TOMLKitError) as error:
        parser.error(f"Could not open workspace: {error}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
