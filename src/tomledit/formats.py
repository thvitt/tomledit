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


def _split_document_marker(text: str) -> tuple[str, str]:
    """Split off leading comments and a `---` document start marker, if present."""
    lines = text.splitlines(keepends=True)
    for i, line in enumerate(lines):
        if line.strip() and not line.lstrip().startswith("#"):
            if line.rstrip() == "---":
                return "".join(lines[: i + 1]), "".join(lines[i + 1 :])
            break
    return "", text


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
        self.header = ""
        self.comments_only = ""
        self._set_indent("")

    def _set_indent(self, text: str) -> None:
        mapping, sequence, offset = detect_indent(text)
        self.yaml.indent(mapping=mapping, sequence=sequence, offset=offset)

    def loads(self, text: str) -> MutableMapping[str, Any]:  # noqa: D102
        self.header, body = _split_document_marker(text)
        self._set_indent(body)
        doc = self.yaml.load(body)
        self.comments_only = body if doc is None else ""
        if doc is None:
            return CommentedMap()
        if not isinstance(doc, MutableMapping):
            raise NotAMappingDocumentError(type(doc).__name__)
        return doc

    def dumps(self, doc: MutableMapping[str, Any]) -> str:  # noqa: D102
        out = io.StringIO()
        if doc:
            self.yaml.dump(doc, out)
        return self.header + self.comments_only + out.getvalue()

    def parse_value(self, text: str) -> Any:  # noqa: ANN401, D102
        return parse_yaml_value(text)


def _is_metadata(body: str) -> bool:
    try:
        return isinstance(YAML().load(body), MutableMapping | None)
    except YAMLError:
        return False


def split_front_matter(text: str) -> tuple[str, str, str] | None:
    """
    Split a Markdown document at its first YAML metadata block, following Pandoc's rules.

    A block starts with a `---` line at the top of the document or after a blank line that is
    not followed by a blank line, and ends with a `---` or `...` line. Its content must be a
    YAML mapping.

    Returns:
        The text up to and including the opening delimiter, the YAML content, and the rest of the
        document starting with the closing delimiter; or None if there is no metadata block.

    """
    lines = text.splitlines(keepends=True)
    for start, line in enumerate(lines):
        if (
            line.rstrip() != "---"
            or (start > 0 and lines[start - 1].strip())
            or start + 1 >= len(lines)
            or not lines[start + 1].strip()
        ):
            continue
        end = next(
            (
                i
                for i in range(start + 1, len(lines))
                if lines[i].rstrip() in {"---", "..."}
            ),
            None,
        )
        if end is None:
            return None
        body = "".join(lines[start + 1 : end])
        if _is_metadata(body):
            return "".join(lines[: start + 1]), body, "".join(lines[end:])
    return None


def _newline_of(text: str) -> str:
    return "\r\n" if "\r\n" in text else "\n"


class MarkdownCodec:
    """The first YAML metadata block of a Markdown document; all other text is kept verbatim."""

    def __init__(self) -> None:  # noqa: D107
        self.yaml = YamlCodec()
        self.text = ""
        self.parts: tuple[str, str, str] | None = None
        self.newline = "\n"

    def loads(self, text: str) -> MutableMapping[str, Any]:  # noqa: D102
        self.text = text
        self.parts = split_front_matter(text)
        if self.parts is None:
            self.newline = _newline_of(text)
            return self.yaml.loads("")
        prefix, body, _ = self.parts
        self.newline = _newline_of(prefix)
        return self.yaml.loads(body.replace("\r\n", "\n"))

    def dumps(self, doc: MutableMapping[str, Any]) -> str:  # noqa: D102
        body = self.yaml.dumps(doc).replace("\n", self.newline)
        if self.parts is not None:
            prefix, _, suffix = self.parts
            return prefix + body + suffix
        if not doc:
            return self.text
        delimiter = "---" + self.newline
        return delimiter + body + delimiter + self.newline + self.text

    def parse_value(self, text: str) -> Any:  # noqa: ANN401, D102
        return parse_yaml_value(text)


class NotAMappingDocumentError(TypeError):
    """Raised when a YAML document's top level is not a mapping."""

    def __init__(self, found: str) -> None:  # noqa: D107
        super().__init__(
            f"Expected a mapping at the top level of the YAML document, found {found}"
        )
