"""Default workspace configuration location and first-run initialization."""

import os
import sys
from pathlib import Path
from shutil import copyfile
from tempfile import NamedTemporaryFile

from endfield_helper.app.paths import user_base_directory, windows_app_directory
from endfield_helper.config import EXAMPLE_CONFIG


def default_config_path() -> Path:
    """Use the user's platform config directory, independent of the launch folder."""
    if sys.platform == "win32":
        return windows_app_directory() / "config.toml"
    if sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = user_base_directory("XDG_CONFIG_HOME", ".config")
    return base / "endfield-helper" / "config.toml"


def initialize_default_config(path: Path) -> None:
    """Create a starter workspace once, preserving any existing file."""
    if path.exists():
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as temporary:
        staged = Path(temporary.name)
    try:
        copyfile(EXAMPLE_CONFIG, staged)
        # Publish complete TOML without overwriting a simultaneous first launch.
        try:
            os.link(staged, path)
        except FileExistsError:
            pass
    finally:
        staged.unlink(missing_ok=True)
