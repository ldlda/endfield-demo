"""Save workspace edits while retaining the original TOML document."""

import os
from collections.abc import MutableMapping
from pathlib import Path
from tempfile import NamedTemporaryFile

import tomlkit
from tomlkit.items import AoT

from endfield_helper.config import Config


def _patch_record(table: MutableMapping, before: dict, changes: dict) -> None:
    """Apply field changes to the existing TOML tables to retain comments."""
    # The raw table can contain legacy keys already normalized by the model.
    removed = table.keys() - changes.keys()
    for key in removed:
        del table[key]
    for key, value in changes.items():
        if value == before.get(key) and (key in table or not removed):
            continue
        if isinstance(value, dict) and key in before and key in table:
            _patch_record(table[key], before[key], value)
        else:
            table[key] = value


def _patch_records(records: AoT, before: list, after: list) -> None:
    """Patch a collection by stable ID so TOML comments stay with their record."""
    previous = {record["id"]: record for record in before}
    updated = {record["id"]: record for record in after}
    if previous.keys() - updated.keys():
        raise ValueError("Removing records is not supported by Save.")
    by_id = {record["id"]: record for record in records}
    for record_id, values in updated.items():
        if record_id in by_id:
            if values != previous[record_id]:
                _patch_record(by_id[record_id], previous[record_id], values)
        else:
            records.append(tomlkit.item(values))


class ConfigDocument:
    """Track the file and the validated values present when it was opened."""

    def __init__(self, path: Path) -> None:
        self.path = path.resolve()
        self._original = self.path.read_bytes()
        self.config = Config.from_toml(self._original.decode("utf-8"))
        self.config.resolve_profile_paths(self.path.parent)
        self._baseline = self.config.model_dump(mode="json", exclude_none=True)

    @property
    def dirty(self) -> bool:
        """Whether the workspace differs from the last loaded or saved values."""
        return self.config.model_dump(mode="json", exclude_none=True) != self._baseline

    def save(self) -> bool:
        """Patch workspace records by stable ID, then replace the file."""
        current = self.config.model_dump(mode="json", exclude_none=True)
        stored_config = Config.model_validate(current)
        if current == self._baseline:
            return False
        # Loaded paths are absolute in both snapshots. Resolve newly entered
        # relative paths from the editor's working directory before writing.
        stored_config.resolve_profile_paths(Path.cwd())
        stored = stored_config.model_dump(mode="json", exclude_none=True)
        document = tomlkit.parse(self._original.decode("utf-8"))
        for key, values in stored.items():
            if current[key] == self._baseline[key]:
                continue
            if isinstance(values, list):
                if key not in document:
                    document[key] = tomlkit.aot()
                _patch_records(document[key], self._baseline[key], values)
            else:
                if key not in document:
                    document[key] = tomlkit.table()
                _patch_record(document[key], self._baseline[key], values)

        data = document.as_string().encode("utf-8")
        Config.from_toml(data.decode("utf-8"))
        temp_path: Path | None = None
        try:
            with NamedTemporaryFile(dir=self.path.parent, delete=False) as temporary:
                temp_path = Path(temporary.name)
                temporary.write(data)
            if self.path.read_bytes() != self._original:
                raise ValueError("Config changed on disk. Reopen it before saving.")
            os.replace(temp_path, self.path)
        finally:
            if temp_path is not None:
                temp_path.unlink(missing_ok=True)
        self._original = data
        self._baseline = current
        return True
