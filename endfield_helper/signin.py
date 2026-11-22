"""Standalone Endfield sign-in CLI used by the akef-signin scheduled task."""

import argparse
import asyncio
import logging
import os
import sys
from pathlib import Path

from rich.logging import RichHandler

from endfield_helper.automations.endfield.workflow import (
    ROOT_DIR,
    _playwright,
    claim_loop,
    logger,
    manual_login,
    notify,
)
from endfield_helper.automations.model import ClaimResult


def configure_logging(*, unattended: bool) -> None:
    """Use one console handler, or a file when launched without standard streams."""
    if sys.stderr is None:
        log_root = (
            Path(os.environ.get("LOCALAPPDATA", ROOT_DIR)) / "endfield-helper" / "logs"
        )
        log_root.mkdir(parents=True, exist_ok=True)
        handler = logging.FileHandler(log_root / "signin.log", encoding="utf-8")
    elif unattended:
        handler = logging.StreamHandler(sys.stderr)
    else:
        handler = RichHandler(rich_tracebacks=True)
    # Configure the workflow logger only when running the standalone CLI.
    for previous in logger.handlers[:]:
        logger.removeHandler(previous)
        previous.close()
    logger.addHandler(handler)
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)-8s %(message)s"))
    logger.setLevel(logging.INFO)
    logger.propagate = False


async def run_claim(*, unattended: bool) -> int:
    """Run the standalone claim flow, offering login only in interactive mode."""
    logger.info("Starting sign-in automation.")
    async with _playwright() as playwright:
        result = await claim_loop(playwright)
        if result is ClaimResult.LOGIN_REQUIRED:
            if unattended:
                logger.warning("Manual login required in unattended mode.")
                return 1
            if not await manual_login(playwright):
                await notify(
                    "Login timed out. Please rerun the script.", title="Login Timeout"
                )
                return 1
            result = await claim_loop(playwright)

        if result is ClaimResult.LOGIN_REQUIRED:
            await notify(
                "Still not logged in. Please check your session.", title="Login Failed"
            )
            return 1
        if result is None:
            await notify(
                "Claim did not finish. Please rerun the script.",
                title="Claim Incomplete",
            )
            return 1
        logger.info("Sign-in reward workflow completed.")
        return 0


def parse_args() -> argparse.Namespace:
    """Parse the mutually exclusive standalone sign-in modes."""

    parser = argparse.ArgumentParser(
        description="Automate sign-in rewards for Endfield."
    )

    mode = parser.add_mutually_exclusive_group()

    mode.add_argument(
        "--manual-login",
        action="store_true",
        help="Open browser for manual login and wait for user to close it.",
    )

    mode.add_argument(
        "--unattended",
        action="store_true",
        help="Run in unattended mode without user interaction.",
    )

    return parser.parse_args()


def main() -> int:
    """Run the standalone browser workflow and return a process exit code."""

    args = parse_args()
    configure_logging(unattended=args.unattended)

    async def run_program() -> int:
        try:
            if args.manual_login:
                async with _playwright() as playwright:
                    return 0 if await manual_login(playwright) else 1
            return await run_claim(unattended=args.unattended)
        except Exception as error:
            logger.exception("Unhandled exception in sign-in helper.")
            await notify(
                f"An error occurred\n{error!s}",
                title="Error",
            )
            raise

    try:
        return asyncio.run(run_program())
    except KeyboardInterrupt:
        # asyncio.run cancels and unwinds the coroutine before raising this.
        logger.info("Interrupted by user.")
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
