"""Implements the edit commands."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

from .formats import parse_toml_value
from .navigate import add_value, del_key, parse_key, set_or_add, set_value

if TYPE_CHECKING:
    from collections.abc import Iterable, MutableMapping

    from .formats import ValueParser

logger = logging.getLogger(__name__)

mode_error = {
    "=": "Cannot set {key} to {value}: {reason}",
    "+": "Cannot append {value} to {key}: {reason}",
    "++": "Cannot append {value} to {key}: {reason}",
    "-": "Cannot remove {key}: {reason}",
    "@": "Cannot set or append value {value} for key {key}: {reason}",
}
modes = mode_error.keys()


def apply_commands(  # noqa: PLR0912
    root: MutableMapping[str, Any],
    args: Iterable[str],
    mode: str = "@",
    *,
    parse: ValueParser = parse_toml_value,
) -> None:
    """
    Apply a series of modifications to a TOML document or a dictionary-like object.

    Args:
        root: The root dictionary to modify. Keys are evaluated with respect to this root.
        args: Sequence of modification arguments. Each argument can be a mode switch, a key, or a value, depending on mode and position.
        mode: The mode to start with. Defaults to "@".
        parse: Converts value arguments to the values to store. Defaults to TOML parsing.

    """
    commands = list(args)
    value = ""
    while commands:
        command = commands.pop(0)
        if command in modes:
            mode = command
            continue

        key = parse_key(command)
        if mode == "-":
            value = ""
        elif mode == "++":
            values = []
            next_value = ""
            while commands and (next_value := commands.pop(0)) not in modes:
                values.append(next_value)
            for value in values:
                add_value(root, key, value, parse=parse)
            if next_value in modes:
                commands.insert(0, next_value)
        elif commands:
            value = commands.pop(0)
        else:
            logger.error(
                mode_error[mode].format(
                    key=command, value="(missing)", reason="no more arguments"
                )
            )
            break

        try:
            match mode:
                case "@":
                    set_or_add(root, key, value, parse=parse)
                case "=":
                    set_value(root, key, value, parse=parse)
                case "+":
                    add_value(root, key, value, parse=parse)
                case "-":
                    del_key(root, key)
        except TypeError as e:
            logger.error(  # noqa: TRY400   we don't need exception details here
                mode_error[mode].format(key=command, value=value, reason=str(e))
            )
