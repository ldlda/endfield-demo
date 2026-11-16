"""Endfield helper package. Importing models or the TUI has no browser side effects."""


def main() -> int:
    """Keep the original command alias without importing browser code eagerly."""
    from endfield_helper.signin import main as signin_main

    return int(signin_main() or 0)
