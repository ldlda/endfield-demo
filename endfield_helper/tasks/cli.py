"""Command-line actions for configured tasks."""

import argparse
import asyncio
import sys

from tomlkit.exceptions import TOMLKitError

from endfield_helper.app.runtime import build_model
from endfield_helper.automations.model import ClaimResult
from endfield_helper.config import Config
from endfield_helper.reporting.cli import task_reporting


def register_commands(commands: argparse._SubParsersAction) -> None:
    """Register task commands and bind each parser to its handler."""
    run = commands.add_parser("run", help="Claim one configured task without login.")
    run.add_argument("task_id", help="Task ID from the configuration.")
    run.add_argument(
        "--notify", action="store_true", help="Send desktop notifications."
    )
    run.set_defaults(handler=run_task)


def run_task(args: argparse.Namespace, parser: argparse.ArgumentParser) -> int:
    """Claim a configured task once and report its outcome through the exit code."""
    if args.config is None:
        parser.error("run requires --config PATH")
    try:
        with task_reporting(notify=args.notify) as report:
            try:
                model = build_model(Config.load(args.config), report)
            except (OSError, ValueError, TOMLKitError) as error:
                report.logger.error("Could not load configuration: %s", error)
                parser.error(f"Could not load configuration: {error}")
            if args.task_id not in model.tasks:
                report.logger.error("Unknown task: %s", args.task_id)
                parser.error(f"Unknown task: {args.task_id}")

            async def claim() -> int:
                result = await model.claim(args.task_id)
                if result is ClaimResult.LOGIN_REQUIRED:
                    await report(
                        f"Task {args.task_id} requires login.", title="Login required"
                    )
                    return 1
                report.logger.info("Task %s finished: %s", args.task_id, result.value)
                if sys.stdout is not None:
                    print(result.value)
                return 0

            try:
                return asyncio.run(claim())
            except KeyboardInterrupt:
                return 130
            except Exception:
                report.logger.exception("Task %s failed", args.task_id)
                return 1
    except OSError as error:
        parser.error(f"Could not prepare task run: {error}")
