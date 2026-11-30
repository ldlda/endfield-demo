"""Inspect and apply saved schedules using the current platform's scheduler."""

import argparse
import json
import sys
from dataclasses import asdict

from tomlkit.exceptions import TOMLKitError

from endfield_helper.config import Config
from endfield_helper.schedules.backend import require_scheduler


def register_commands(commands: argparse._SubParsersAction) -> None:
    """Register the schedule command group."""
    schedule = commands.add_parser("schedule", help="Inspect saved schedules.")
    subcommands = schedule.add_subparsers(required=True)
    preview = subcommands.add_parser(
        "preview", help="Preview the Windows launch action."
    )
    preview.add_argument("schedule_id", help="Schedule ID from the configuration.")
    preview.set_defaults(handler=_preview)
    register = subcommands.add_parser(
        "register", help="Create a Windows scheduled task for each selected pair."
    )
    register.add_argument("schedule_id", help="Schedule ID from the configuration.")
    register.add_argument(
        "task_ids", nargs="*", metavar="TASK_ID", help="Linked task IDs (default: all)."
    )
    register.add_argument(
        "--validate-only",
        action="store_true",
        help="Ask Windows to validate without registering.",
    )
    register.set_defaults(handler=_register)
    update = subcommands.add_parser(
        "update", help="Apply a saved schedule to its existing Windows task."
    )
    update.add_argument("schedule_id", help="Schedule ID from the configuration.")
    update.add_argument("task_id", nargs="?", help="Linked task ID if needed.")
    update.set_defaults(handler=_update)
    status = subcommands.add_parser("status", help="Read an existing Windows task.")
    status.add_argument("schedule_id", help="Schedule ID from the configuration.")
    status.add_argument("task_id", nargs="?", help="Linked task ID if needed.")
    status.add_argument(
        "--xml", action="store_true", help="Print the effective Windows task XML."
    )
    status.set_defaults(handler=_status)


def _load_schedule(args: argparse.Namespace, parser: argparse.ArgumentParser):
    if args.config is None:
        parser.error("schedule commands require --config PATH")
    try:
        config_path = args.config.resolve()
        config = Config.load(config_path)
        schedule = next(
            (item for item in config.schedules if item.id == args.schedule_id), None
        )
        if schedule is None:
            parser.error(f"Unknown schedule: {args.schedule_id}")
    except (OSError, ValueError, TOMLKitError) as error:
        parser.error(str(error))
    return config_path, schedule


def _preview(args: argparse.Namespace, parser: argparse.ArgumentParser) -> int:
    config_path, schedule = _load_schedule(args, parser)
    try:
        scheduler = require_scheduler()
        actions = [
            {"task_id": task_id, **asdict(scheduler.build_action(config_path, task_id))}
            for task_id in schedule.task_ids
        ]
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(
        json.dumps(
            {"schedule": schedule.model_dump(mode="json"), "actions": actions},
            indent=2,
        )
    )
    return 0


def _register(args: argparse.Namespace, parser: argparse.ArgumentParser) -> int:
    config_path, schedule = _load_schedule(args, parser)
    try:
        results = require_scheduler().register_schedule(
            config_path,
            schedule,
            args.task_ids or None,
            validate_only=args.validate_only,
        )
    except (OSError, ValueError) as error:
        parser.error(str(error))
    verb = "Validated" if args.validate_only else "Registered"
    for result in results:
        if result.error is None:
            print(f"{verb} {result.task_id}: {result.path}")
        else:
            print(f"{result.task_id}: {result.error}", file=sys.stderr)
    return int(any(result.error is not None for result in results))


def _update(args: argparse.Namespace, parser: argparse.ArgumentParser) -> int:
    config_path, schedule = _load_schedule(args, parser)
    try:
        name = require_scheduler().update_schedule(config_path, schedule, args.task_id)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(f"Updated: {name}")
    return 0


def _status(args: argparse.Namespace, parser: argparse.ArgumentParser) -> int:
    config_path, schedule = _load_schedule(args, parser)
    try:
        task = require_scheduler().query_schedule(config_path, schedule, args.task_id)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    if args.xml:
        print(task.definition)
        return 0

    print(f"Task: {task.path}")
    print(f"State: {task.state} ({'enabled' if task.enabled else 'disabled'})")
    print(f"Last run: {task.last_run or 'Never'}")
    if task.last_run is not None:
        print(f"Last result: 0x{task.last_result & 0xFFFFFFFF:08X}")
    print(f"Next run: {task.next_run or 'None scheduled'}")
    return 0
