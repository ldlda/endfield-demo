"""Save workspace edits while retaining the original TOML document."""

import os
from pathlib import Path
from tempfile import NamedTemporaryFile

import tomlkit

from endfield_helper.config import Config


class ConfigDocument:
    """Track the file and the validated values present when it was opened."""

    def __init__(self, path: Path) -> None:
        self.path = path.resolve()
        self._original = self.path.read_bytes()
        self.config = Config.from_toml(self._original.decode("utf-8"))
        self.config.resolve_profile_paths(self.path.parent)
        self._baseline = self.config.model_dump(mode="json", exclude_none=True)

    def save(self) -> bool:
        """Patch added and edited tasks/profiles by stable ID, then replace the file."""
        current = self.config.model_dump(mode="json", exclude_none=True)
        Config.model_validate(current)
        if current == self._baseline:
            return False
        document = tomlkit.parse(self._original.decode("utf-8"))
        for key in ("profiles", "tasks"):
            before = {record["id"]: record for record in self._baseline[key]}
            after = {record["id"]: record for record in current[key]}
            if before.keys() - after.keys():
                raise ValueError("Removing records is not supported by Save.")
            if before == after:
                continue
            if key not in document:
                document[key] = tomlkit.aot()
            records = document[key]
            by_id = {record["id"]: record for record in records}
            for record_id, values in after.items():
                changes = {
                    field: value
                    for field, value in values.items()
                    if before.get(record_id, {}).get(field) != value
                }
                if "data_dir" in changes:
                    # New editor paths currently refer to the workspace's working
                    # directory. Store the same location for future launches.
                    changes["data_dir"] = str(Path(changes["data_dir"]).resolve())
                if record_id in by_id:
                    by_id[record_id].update(changes)
                else:
                    records.append(tomlkit.item(changes))

        if current["schedules"] != self._baseline["schedules"]:
            raise ValueError("Editing schedules is not supported by Save.")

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
