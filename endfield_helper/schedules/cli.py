"""Inspect how saved schedules will run on Windows."""

import argparse
import json
from dataclasses import asdict

from tomlkit.exceptions import TOMLKitError

from endfield_helper.config import Config
from endfield_helper.schedules.windows import build_action


def register_commands(commands: argparse._SubParsersAction) -> None:
    """Register the schedule command group."""
    schedule = commands.add_parser("schedule", help="Inspect saved schedules.")
    subcommands = schedule.add_subparsers(required=True)
    preview = subcommands.add_parser(
        "preview", help="Preview the Windows launch action."
    )
    preview.add_argument("schedule_id", help="Schedule ID from the configuration.")
    preview.set_defaults(handler=_preview)


def _preview(args: argparse.Namespace, parser: argparse.ArgumentParser) -> int:
    if args.config is None:
        parser.error("schedule preview requires --config PATH")
    try:
        config_path = args.config.resolve()
        config = Config.load(config_path)
        schedule = next(
            (item for item in config.schedules if item.id == args.schedule_id), None
        )
        if schedule is None:
            parser.error(f"Unknown schedule: {args.schedule_id}")
        action = build_action(config_path, schedule)
    except (OSError, ValueError, TOMLKitError) as error:
        parser.error(str(error))

    print(
        json.dumps(
            {"schedule": schedule.model_dump(mode="json"), "action": asdict(action)},
            indent=2,
        )
    )
    return 0
