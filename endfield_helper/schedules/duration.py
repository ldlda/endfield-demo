"""Exact display units for schedule retry delays."""

DELAY_UNITS = (("Seconds", 1), ("Minutes", 60), ("Hours", 3600))


def delay_unit(seconds: int) -> tuple[str, int]:
    """Choose the largest unit that displays the delay without rounding."""
    return next(unit for unit in reversed(DELAY_UNITS) if seconds % unit[1] == 0)


def format_delay(seconds: int) -> str:
    """Display a delay as a number and its correctly inflected unit."""
    name, factor = delay_unit(seconds)
    count = seconds // factor
    label = name.lower()
    return f"{count} {label.removesuffix('s') if count == 1 else label}"
