"""Format-specific handling of documents and values."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import tomlkit
from ruamel.yaml import YAML, YAMLError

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
