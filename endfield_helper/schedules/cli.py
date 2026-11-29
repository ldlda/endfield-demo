"""Inspect how saved schedules will run on Windows."""

import argparse
import json
from dataclasses import asdict

from tomlkit.exceptions import TOMLKitError

from endfield_helper.config import Config
from endfield_helper.schedules.windows import (
    build_action,
    register_schedule,
    update_schedule,
)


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
        "register", help="Create a Windows scheduled task."
    )
    register.add_argument("schedule_id", help="Schedule ID from the configuration.")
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
    update.set_defaults(handler=_update)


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
        action = build_action(config_path, schedule)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(
        json.dumps(
            {"schedule": schedule.model_dump(mode="json"), "action": asdict(action)},
            indent=2,
        )
    )
    return 0


def _register(args: argparse.Namespace, parser: argparse.ArgumentParser) -> int:
    config_path, schedule = _load_schedule(args, parser)
    try:
        name = register_schedule(
            config_path, schedule, validate_only=args.validate_only
        )
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(f"{'Validated' if args.validate_only else 'Registered'}: {name}")
    return 0


def _update(args: argparse.Namespace, parser: argparse.ArgumentParser) -> int:
    config_path, schedule = _load_schedule(args, parser)
    try:
        name = update_schedule(config_path, schedule)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(f"Updated: {name}")
    return 0
