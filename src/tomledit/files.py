from __future__ import annotations

import logging
from pathlib import Path
from typing import TYPE_CHECKING

import tomlkit

if TYPE_CHECKING:
    from types import TracebackType

logger = logging.getLogger(__name__)


def find_in_parents(name: str) -> Path:
    """
    Find the nearest file of the given name by walking the directory hierarchy upwards.

    Args:
        name: a file name, e.g., "pyproject.toml"

    """
    path = Path().absolute()
    while not (path / name).exists() and path.parents:
        path = path.parent
    file = path / name
    if file.exists():
        return file
    else:
        return Path(name)


class edit_toml:  # noqa: N801
    """
    Context manager to edit the given TOML file.

    The context manager returns a `tomlkit.TOMLDocument` (that can be used like a dictionary).
    Upon leaving the `with` block, the document is written back to the given file.

    Example:
        with edit_toml("example.toml") as doc:
            doc["foo"] = "bar"

    """

    def __init__(self, filename: str | Path | None, backup: bool = False) -> None:
        """
        Edit the given toml file.

        Args:
            filename: The file to edit
            backup: If true, create a backup file on writing (named filename + '~')

        """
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

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
        /,
    ) -> None:
        if self.backup and self.file.exists():
            backup_file = self.file.with_suffix(self.file.suffix + "~")
            if backup_file.exists():
                backup_file.unlink()
            self.file.rename(backup_file)
            logger.info("Backup created at %s", backup_file)
        with self.file.open("w", encoding="utf-8") as f:
            tomlkit.dump(self.doc, f)
