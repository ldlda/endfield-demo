"""Textual selection marks that are readable without color."""

from rich.segment import Segment
from textual.strip import Strip
from textual.widgets import SelectionList


class CheckList(SelectionList[str]):
    """Show checked options as [x] and unchecked options as [ ]."""

    def render_line(self, y: int) -> Strip:
        line = super().render_line(y)
        segments = list(line)
        if len(segments) < 4 or segments[0].style is None:
            return line
        index = segments[0].style.meta.get("option")
        if not isinstance(index, int) or not 0 <= index < self.option_count:
            return line

        # SelectionList puts its three-cell toggle first. Keep its mouse-hit
        # metadata and width so the marker remains clickable and aligned.
        option = self.get_option_at_index(index)
        marker = "[x]" if option.value in self.selected else "[ ]"
        return Strip(
            [Segment(marker, segments[1].style), *segments[3:]], line.cell_length
        )
