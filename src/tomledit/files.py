from __future__ import annotations

import logging
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal

from .formats import MarkdownCodec, TomlCodec, YamlCodec

if TYPE_CHECKING:
    from collections.abc import MutableMapping
    from types import TracebackType

    from .formats import Codec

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


type Format = Literal["toml", "yaml", "markdown"]

FORMAT_BY_SUFFIX: dict[str, Format] = {
    ".toml": "toml",
    ".yaml": "yaml",
    ".yml": "yaml",
    ".md": "markdown",
    ".markdown": "markdown",
    ".qmd": "markdown",
    ".rmd": "markdown",
}

CODECS: dict[Format, type[Codec]] = {
    "toml": TomlCodec,
    "yaml": YamlCodec,
    "markdown": MarkdownCodec,
}


def detect_format(path: Path) -> Format:
    """Guess the file format from the file name's extension, defaulting to TOML."""
    return FORMAT_BY_SUFFIX.get(path.suffix.lower(), "toml")


def codec_for(fmt: Format) -> Codec:
    """Return a fresh codec for the given format."""
    return CODECS[fmt]()


class edit_document:  # noqa: N801
    """
    Context manager to edit the given TOML, YAML or Markdown file.

    The context manager returns a mapping that represents the document (or, for Markdown, its
    first YAML metadata block). Upon leaving the `with` block, the document is written back to the
    given file.

    Example:
        with edit_document("example.toml") as doc:
            doc["foo"] = "bar"

    """

    def __init__(
        self,
        filename: str | Path | None,
        *,
        format: Format | None = None,  # noqa: A002
        backup: bool = False,
    ) -> None:
        """
        Edit the given file.

        Args:
            filename: The file to edit, by default the nearest pyproject.toml
            format: The file format, by default guessed from the file name
            backup: If true, create a backup file on writing (named filename + '~')

        """
        self.backup = backup
        self.file = (
            find_in_parents("pyproject.toml") if filename is None else Path(filename)
        )
        self.codec = codec_for(format or detect_format(self.file))
        text = (
            self.file.read_text(encoding="utf-8", newline="")
            if self.file.exists()
            else ""
        )
        self.doc = self.codec.loads(text)

    def __enter__(self) -> MutableMapping[str, Any]:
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
            backup_file.unlink(missing_ok=True)
            self.file.rename(backup_file)
            logger.info("Backup created at %s", backup_file)
        self.file.write_text(self.codec.dumps(self.doc), encoding="utf-8", newline="")


def edit_toml(filename: str | Path | None, backup: bool = False) -> edit_document:
    """Edit the given file as TOML, see `edit_document`."""
    return edit_document(filename, format="toml", backup=backup)
