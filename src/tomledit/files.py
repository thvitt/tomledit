import logging
from pathlib import Path

import tomlkit

logger = logging.getLogger(__name__)


def find_in_parents(name: str) -> Path:
    path = Path().absolute()
    while not (path / name).exists() and path.parents:
        path = path.parent
    file = path / name
    if file.exists():
        return file
    else:
        return Path(name)


class edit_toml:
    def __init__(self, filename: str | Path | None, backup: bool = False) -> None:
        self.backup = backup
        if filename is None:
            file = find_in_parents("pyproject.toml")
        elif not isinstance(filename, Path):
            file = Path(filename)
        else:
            file = Path(filename)
        self.file = file
        if self.file.exists():
            with self.file.open("rb") as f:
                self.doc = tomlkit.load(f)
        else:
            self.doc = tomlkit.TOMLDocument()

    def __enter__(self) -> tomlkit.TOMLDocument:
        return self.doc

    def __exit__(self, exc_type, exc_value, traceback):
        if self.backup and self.file.exists():
            backup_file = self.file.with_suffix(self.file.suffix + "~")
            if backup_file.exists():
                backup_file.unlink()
            self.file.rename(backup_file)
            logger.info("Backup created at %s", backup_file)
        with self.file.open("w", encoding="utf-8") as f:
            tomlkit.dump(self.doc, f)
