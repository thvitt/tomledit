"""Format-specific handling of documents and values."""

from __future__ import annotations

import io
import re
from abc import ABC, abstractmethod
from collections.abc import MutableMapping
from itertools import pairwise
from typing import TYPE_CHECKING, Any, ClassVar, override

import tomlkit
from ruamel.yaml import YAML, YAMLError
from ruamel.yaml.comments import CommentedMap

if TYPE_CHECKING:
    from collections.abc import Callable

    type ValueParser = Callable[[str], Any]


class Codec(ABC):
    """Converts between a file's text and an editable mapping."""

    @abstractmethod
    def loads(self, text: str) -> MutableMapping[str, Any]:
        """Parse the text into an editable mapping."""

    @abstractmethod
    def dumps(self, doc: MutableMapping[str, Any]) -> str:
        """Serialize the mapping, as returned by `loads`, to text."""

    @staticmethod
    @abstractmethod
    def parse_value(text: str) -> Any:  # noqa: ANN401
        """Parse a value given on the command line."""


class TomlCodec(Codec):
    """TOML documents via tomlkit."""

    @override
    def loads(self, text: str) -> MutableMapping[str, Any]:
        return tomlkit.parse(text)

    @override
    def dumps(self, doc: MutableMapping[str, Any]) -> str:
        return tomlkit.dumps(doc)

    @override
    @staticmethod
    def parse_value(text: str) -> Any:
        """Parse text as a TOML value, falling back to the plain string."""
        try:
            return tomlkit.value(text)
        except ValueError:
            return text


class YamlCodec(Codec):
    """YAML documents via ruamel.yaml, keeping comments, quotes and indentation style."""

    NULLS: ClassVar = frozenset({"null", "Null", "NULL", "~"})
    DEFAULT_MAPPING_INDENT: ClassVar = 2
    DEFAULT_SEQUENCE_OFFSET: ClassVar = 2
    DASH_WIDTH: ClassVar = 2
    OPENS_BLOCK: ClassVar = re.compile(r":\s*(#.*)?$")
    SEQUENCE_ITEM: ClassVar = re.compile(r"^\s*-(\s|$)")
    LEADING_SPACE_AND_DASHES: ClassVar = re.compile(r"(?:\s*-(?:\s+|$))*\s*")

    def __init__(self) -> None:  # noqa: D107
        self.yaml = YAML()
        self.yaml.preserve_quotes = True
        self.yaml.width = 4096
        self.header = ""
        self.comments_only = ""
        self._set_indent("")

    @override
    def loads(self, text: str) -> MutableMapping[str, Any]:
        self.header, body = self.split_document_marker(text)
        self._set_indent(body)
        doc = self.yaml.load(body)
        self.comments_only = body if doc is None else ""
        if doc is None:
            return CommentedMap()
        if not isinstance(doc, MutableMapping):
            raise NotAMappingDocumentError(type(doc).__name__)
        return doc

    @override
    def dumps(self, doc: MutableMapping[str, Any]) -> str:
        out = io.StringIO()
        if doc:
            self.yaml.dump(doc, out)
        return self.header + self.comments_only + out.getvalue()

    @override
    @staticmethod
    def parse_value(text: str) -> Any:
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
            return None if text.strip() in YamlCodec.NULLS else text
        if isinstance(value, dict | list) and not text.lstrip().startswith(("[", "{")):
            return text
        return value

    def _set_indent(self, text: str) -> None:
        mapping, sequence, offset = self.detect_indent(text)
        self.yaml.indent(mapping=mapping, sequence=sequence, offset=offset)

    @classmethod
    def detect_indent(cls, text: str) -> tuple[int, int, int]:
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
            if not cls.OPENS_BLOCK.search(previous):
                continue
            parent = cls._content_column(previous)
            if cls.SEQUENCE_ITEM.match(current):
                offset = len(current) - len(current.lstrip()) - parent
                if offset >= 0:
                    offsets.append(offset)
            elif (indent := cls._content_column(current) - parent) > 0:
                mapping_indents.append(indent)
        mapping = min(mapping_indents, default=cls.DEFAULT_MAPPING_INDENT)
        offset = min(offsets, default=cls.DEFAULT_SEQUENCE_OFFSET)
        return mapping, offset + cls.DASH_WIDTH, offset

    @classmethod
    def _content_column(cls, line: str) -> int:
        """Return the column at which a line's content starts, skipping sequence dashes."""
        content = cls.LEADING_SPACE_AND_DASHES.sub("", line, count=1)
        return len(line) - len(content)

    @staticmethod
    def split_document_marker(text: str) -> tuple[str, str]:
        """Split off leading comments and a `---` document start marker, if present."""
        lines = text.splitlines(keepends=True)
        for i, line in enumerate(lines):
            if line.strip() and not line.lstrip().startswith("#"):
                if line.rstrip() == "---":
                    return "".join(lines[: i + 1]), "".join(lines[i + 1 :])
                break
        return "", text


class MarkdownCodec(YamlCodec):
    """The first YAML metadata block of a Markdown document; all other text is kept verbatim."""

    def __init__(self) -> None:  # noqa: D107
        super().__init__()
        self.text = ""
        self.parts: tuple[str, str, str] | None = None
        self.newline = "\n"

    @override
    def loads(self, text: str) -> MutableMapping[str, Any]:
        self.text = text
        self.parts = self.split_front_matter(text)
        if self.parts is None:
            self.newline = self._newline_of(text)
            return super().loads("")
        prefix, body, _ = self.parts
        self.newline = self._newline_of(prefix)
        return super().loads(body.replace("\r\n", "\n"))

    @override
    def dumps(self, doc: MutableMapping[str, Any]) -> str:
        body = super().dumps(doc).replace("\n", self.newline)
        if self.parts is not None:
            prefix, _, suffix = self.parts
            return prefix + body + suffix
        if not doc:
            return self.text
        delimiter = "---" + self.newline
        return delimiter + body + delimiter + self.newline + self.text

    @classmethod
    def split_front_matter(cls, text: str) -> tuple[str, str, str] | None:
        """
        Split a Markdown document at its first YAML metadata block, following Pandoc's rules.

        A block starts with a `---` line at the top of the document or after a blank line that
        is not followed by a blank line, and ends with a `---` or `...` line. Its content must be
        a YAML mapping.

        Returns:
            The text up to and including the opening delimiter, the YAML content, and the rest of
            the document starting with the closing delimiter; or None if there is no metadata
            block.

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
            if cls._is_metadata(body):
                return "".join(lines[: start + 1]), body, "".join(lines[end:])
        return None

    @staticmethod
    def _is_metadata(body: str) -> bool:
        try:
            return isinstance(YAML().load(body), MutableMapping | None)
        except YAMLError:
            return False

    @staticmethod
    def _newline_of(text: str) -> str:
        return "\r\n" if "\r\n" in text else "\n"


class NotAMappingDocumentError(TypeError):
    """Raised when a YAML document's top level is not a mapping."""

    def __init__(self, found: str) -> None:  # noqa: D107
        super().__init__(
            f"Expected a mapping at the top level of the YAML document, found {found}"
        )
