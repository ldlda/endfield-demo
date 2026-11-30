"""Register feature commands and launch the workspace by default."""

import argparse
import subprocess
import sys
from collections.abc import Callable
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

from tomlkit.exceptions import TOMLKitError

from endfield_helper.config import Config
from endfield_helper.config.document import ConfigDocument
from endfield_helper.config.paths import default_config_path, initialize_default_config
from endfield_helper.schedules.cli import (
    register_commands as register_schedule_commands,
)
from endfield_helper.tasks.cli import register_commands as register_task_commands


def main(
    *,
    workspace_handler: Callable[[Path | None], int] | None = None,
) -> int:
    """Dispatch to the command handler selected by argparse."""
    parser = argparse.ArgumentParser(
        description="Open the Endfield workspace or run a configured task.",
        epilog="Run without a command to open the TUI. Put --config before the command.",
    )
    paths = parser.add_mutually_exclusive_group()
    paths.add_argument(
        "--config",
        type=Path,
        help="Use this TOML file instead of the per-user workspace.",
    )
    paths.add_argument(
        "--in-memory", action="store_true", help="Open a scratch workspace."
    )
    try:
        installed_version = version("endfield-helper")
    except PackageNotFoundError:
        installed_version = "uninstalled"
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {installed_version}"
    )

    def dispatch_workspace(
        args: argparse.Namespace, parser: argparse.ArgumentParser
    ) -> int:
        try:
            path = args.config
            if path is None and not args.in_memory:
                path = default_config_path()
                initialize_default_config(path)
            return (workspace_handler or open_workspace)(path)
        except (OSError, ValueError, TOMLKitError) as error:
            parser.error(f"Could not open workspace: {error}")

    parser.set_defaults(handler=dispatch_workspace)
    commands = parser.add_subparsers(dest="command")
    register_task_commands(commands)
    register_schedule_commands(commands)
    install = commands.add_parser(
        "install-browser", help="Install the Chromium build required by this app."
    )
    install.set_defaults(handler=_install_browser, needs_config=False)
    args = parser.parse_args()
    if args.command is not None:
        if args.in_memory:
            parser.error("--in-memory is only available when opening the workspace")
        if args.config is None and getattr(args, "needs_config", True):
            args.config = default_config_path()
            if not args.config.is_file():
                parser.error(
                    f"Default config is missing: {args.config}. Open the workspace first or pass --config PATH."
                )
    return args.handler(args, parser)


def _install_browser(_args: argparse.Namespace, parser: argparse.ArgumentParser) -> int:
    """Install Chromium using Playwright from the current app environment."""
    if getattr(sys, "frozen", False):
        print("Chromium is included in this bundle.")
        return 0
    try:
        return subprocess.run(
            [sys.executable, "-m", "playwright", "install", "chromium"], check=False
        ).returncode
    except KeyboardInterrupt:
        return 130
    except OSError as error:
        parser.error(f"Could not start the browser installer: {error}")


def open_workspace(config_path: Path | None) -> int:
    """Load the chosen workspace and start Textual."""
    document = ConfigDocument(config_path) if config_path is not None else None
    config = document.config if document is not None else Config.example()
    from endfield_helper.ui.app import run_tui

    run_tui(config, document)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
