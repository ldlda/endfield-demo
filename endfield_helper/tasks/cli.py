"""Command-line actions for configured tasks."""

import argparse
import asyncio
import logging
import sys
from collections.abc import Callable

from tomlkit.exceptions import TOMLKitError

from endfield_helper.app.runtime import build_model
from endfield_helper.automations.model import ClaimResult
from endfield_helper.config import Config


async def report_to_stderr(
    message: str, *, title: str, on_clicked: Callable[[], object] | None = None
) -> None:
    """Report progress without opening a notification or waiting for a click."""
    print(f"{title}: {message}", file=sys.stderr)


def register_commands(commands: argparse._SubParsersAction) -> None:
    """Register task commands and bind each parser to its handler."""
    run = commands.add_parser("run", help="Claim one configured task without login.")
    run.add_argument("task_id", help="Task ID from the configuration.")
    run.set_defaults(handler=run_task)


def run_task(args: argparse.Namespace, parser: argparse.ArgumentParser) -> int:
    """Claim a configured task once and report its outcome through the exit code."""
    if args.config is None:
        parser.error("run requires --config PATH")
    try:
        model = build_model(Config.load(args.config), report_to_stderr)
    except (OSError, ValueError, TOMLKitError) as error:
        parser.error(f"Could not load configuration {args.config}: {error}")
    if args.task_id not in model.tasks:
        parser.error(f"Unknown task: {args.task_id}")
    try:
        result = asyncio.run(model.claim(args.task_id))
    except KeyboardInterrupt:
        return 130
    except Exception:
        # An automation failure is a failed process run for the scheduler.
        logging.getLogger(__name__).exception("Task %s failed", args.task_id)
        return 1
    if result is ClaimResult.LOGIN_REQUIRED:
        print(f"Task {args.task_id} requires login.", file=sys.stderr)
        return 1
    print(result.value)
    return 0
