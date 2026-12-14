"""Format-specific handling of documents and values."""

from __future__ import annotations

import io
import re
from collections.abc import MutableMapping
from itertools import pairwise
from typing import TYPE_CHECKING, Any, Protocol

import tomlkit
from ruamel.yaml import YAML, YAMLError
from ruamel.yaml.comments import CommentedMap

if TYPE_CHECKING:
    from collections.abc import Callable

    type ValueParser = Callable[[str], Any]

YAML_NULLS = frozenset({"null", "Null", "NULL", "~"})


def parse_toml_value(text: str) -> Any:  # noqa: ANN401
    """Parse text as a TOML value, falling back to the plain string."""
    try:
        return tomlkit.value(text)
    except ValueError:
        return text


def parse_yaml_value(text: str) -> Any:  # noqa: ANN401
    """
    Parse text as a YAML scalar or flow collection, falling back to the plain string.

    Block collections (like `key: value` or `- item`) are not accepted, so text
    containing a colon or starting with a dash stays a string.
    """
    try:
        value = YAML().load(text)
    except YAMLError:
        return text
    if value is None:
        return None if text.strip() in YAML_NULLS else text
    if isinstance(value, dict | list) and not text.lstrip().startswith(("[", "{")):
        return text
    return value


DEFAULT_MAPPING_INDENT = 2
DEFAULT_SEQUENCE_OFFSET = 2
DASH_WIDTH = 2

_OPENS_BLOCK = re.compile(r":\s*(#.*)?$")
_SEQUENCE_ITEM = re.compile(r"^\s*-(\s|$)")
_LEADING_SPACE_AND_DASHES = re.compile(r"(?:\s*-(?:\s+|$))*\s*")


def _content_column(line: str) -> int:
    """Return the column at which a line's content starts, skipping sequence dashes."""
    return _LEADING_SPACE_AND_DASHES.match(line).end()


def detect_indent(text: str) -> tuple[int, int, int]:
    """
    Guess the block indentation style used in the given YAML text.

    Returns:
        mapping indent, sequence indent and sequence dash offset, as expected by `YAML.indent`.

    """
    lines = [
        line
        for line in text.splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]
    mapping_indents: list[int] = []
    offsets: list[int] = []
    for previous, current in pairwise(lines):
        if not _OPENS_BLOCK.search(previous):
            continue
        parent = _content_column(previous)
        if _SEQUENCE_ITEM.match(current):
            offset = len(current) - len(current.lstrip()) - parent
            if offset >= 0:
                offsets.append(offset)
        elif (indent := _content_column(current) - parent) > 0:
            mapping_indents.append(indent)
    mapping = min(mapping_indents, default=DEFAULT_MAPPING_INDENT)
    offset = min(offsets, default=DEFAULT_SEQUENCE_OFFSET)
    return mapping, offset + DASH_WIDTH, offset


class Codec(Protocol):
    """Converts between a file's text and an editable mapping."""

    def loads(self, text: str) -> MutableMapping[str, Any]:
        """Parse the text into an editable mapping."""
        ...

    def dumps(self, doc: MutableMapping[str, Any]) -> str:
        """Serialize the mapping, as returned by `loads`, to text."""
        ...

    def parse_value(self, text: str) -> Any:  # noqa: ANN401
        """Parse a value given on the command line."""
        ...


class TomlCodec:
    """TOML documents via tomlkit."""

    def loads(self, text: str) -> MutableMapping[str, Any]:  # noqa: D102
        return tomlkit.parse(text)

    def dumps(self, doc: MutableMapping[str, Any]) -> str:  # noqa: D102
        return tomlkit.dumps(doc)

    def parse_value(self, text: str) -> Any:  # noqa: ANN401, D102
        return parse_toml_value(text)


class YamlCodec:
    """YAML documents via ruamel.yaml, keeping comments, quotes and indentation style."""

    def __init__(self) -> None:  # noqa: D107
        self.yaml = YAML()
        self.yaml.preserve_quotes = True
        self.yaml.width = 4096
        self._set_indent("")

    def _set_indent(self, text: str) -> None:
        mapping, sequence, offset = detect_indent(text)
        self.yaml.indent(mapping=mapping, sequence=sequence, offset=offset)

    def loads(self, text: str) -> MutableMapping[str, Any]:  # noqa: D102
        self._set_indent(text)
        doc = self.yaml.load(text)
        if doc is None:
            return CommentedMap()
        if not isinstance(doc, MutableMapping):
            raise NotAMappingDocumentError(type(doc).__name__)
        return doc

    def dumps(self, doc: MutableMapping[str, Any]) -> str:  # noqa: D102
        out = io.StringIO()
        self.yaml.dump(doc, out)
        return out.getvalue()

    def parse_value(self, text: str) -> Any:  # noqa: ANN401, D102
        return parse_yaml_value(text)


class NotAMappingDocumentError(TypeError):
    """Raised when a YAML document's top level is not a mapping."""

    def __init__(self, found: str) -> None:  # noqa: D107
        super().__init__(
            f"Expected a mapping at the top level of the YAML document, found {found}"
        )
