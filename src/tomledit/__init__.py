"""Edit a TOML file."""

from __future__ import annotations  # noqa: I001

import logging
from typing import Annotated

from cyclopts import App, Parameter
from rich.logging import RichHandler

from .commands import apply_commands
from .files import (  # noqa: TC001
    CODECS,
    Format,
    detect_format,
    edit_document,
    find_in_parents,
)
from .navigate import (
    get_mapping,
    parse_key,
)

from pathlib import Path  # noqa: TC003

app = App(help_format="markdown", usage="Usage: te [OPTIONS] ARGS")
logger = logging.getLogger(__name__)


@app.default()
def main(
    *args: Annotated[str, Parameter(allow_leading_hyphen=True, required=True)],
    file: Annotated[Path | None, Parameter(["-f", "--file"])] = None,
    find: Annotated[str, Parameter(["-F", "--find"])] = "pyproject.toml",
    prefix: Annotated[str | None, Parameter(["-p", "--prefix"])] = None,
    format: Annotated[Format | None, Parameter(["-t", "--format"])] = None,  # noqa: A002
    backup: Annotated[bool, Parameter(["-b", "--backup"])] = False,
    verbose: Annotated[bool, Parameter(["-v", "--verbose"])] = False,
) -> None:
    """
    Edit a TOML or YAML file, or the YAML front matter of a Markdown file, by default `pyproject.toml`.

    The given arguments are interpreted as a series of key-value pairs or mode switches. The keys
    are expected to be in the same format as expected in the [] in a TOML file, e.g.,
    `super.sub."dotted.key"`. The values can be either plain strings or any valid TOML value.

    The mode switches are @, =, + and - and determine the interpretation of the following values
    until the next mode switch or the end of the arguments. The default mode is @ (auto). The modes
    work as follows:

    | switch   | mode   | arguments           | description                                                                                                                                                                                                      |
    | -------- | ------ | ---------------     | -------------                                                                                                                                                                                                    |
    | @        | auto   | key value ...       | If the key points to a list, the value is appended. Otherwise, the entry at the key is set to the value, replacing any existing value.                                                                           |
    | =        | set    | key value ...       | The entry at the key is set to the value, replacing any existing value.                                                                                                                                          |
    | +        | add    | key value ...       | If the key points to a list, the value is appended. If the key does not exist, it is created as a list with the value. If the key exists and is not a list, it is converted to a list and the value is appended. |
    | ++       | extend | key value value ... | Like add, but after one key all arguments are values up to the next mode switch
    | -        | remove | key ...             | The entries at the given keys are removed. If the key points to a list, the value is removed from the list.                                                                                                      |


    Args:
        args: mode switches, keys and values as outlined above.
        file: if present, the file on which to work.
        find: if _file_ is not given, find a file with this name in the current directory or its parents.
        format: toml, yaml or markdown (edits the first YAML block). By default, guessed from the file extension: .yaml/.yml are YAML, .md/.markdown/.qmd/.Rmd are Markdown, everything else TOML.
        prefix: if present (e.g., tool.uv), all keys are below this prefix.
        backup: if true, create a backup of the file before writing changes.
        verbose: report on the operations performed

    """
    logging.basicConfig(
        level=logging.INFO if verbose else logging.WARNING,
        handlers=[RichHandler(show_time=False)],
        format="%(message)s",
    )

    if file is None:
        file = find_in_parents(find)

    if format is None:
        format = detect_format(file)  # noqa: A001

    with edit_document(file, format=format, backup=backup) as doc:
        if prefix is not None:
            prefix_ = parse_key(prefix)
            root = get_mapping(doc, prefix_)
            logger.info("Editing %s, table %s", file, prefix)
        else:
            root = doc
            logger.info("Editing %s", file)

        apply_commands(root, args, mode="@", parse=CODECS[format].parse_value)
