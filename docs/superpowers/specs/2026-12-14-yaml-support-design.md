# YAML and Markdown front matter support

## Intent

`te` should edit YAML as well as TOML. That covers plain YAML files such as
`_quarto.yml` and the metadata block of Quarto, Pandoc and R Markdown
documents. It is used for one-off changes from the command line, e.g.
`te -f paper.qmd format.html.toc true`.

## Goals

- Edit `.yaml` and `.yml` files and the first YAML block in Markdown-like
  documents with the existing modes (`@ = + ++ -`), key syntax, `--prefix`
  and `--backup`.
- Keep everything outside the YAML block byte for byte: text, line endings
  and other YAML blocks.
- Inside the block, keep comments, key order, quoting and style as far as
  ruamel.yaml's round-trip mode allows.
- Read values typed on the command line as YAML: numbers (`6.5`, `42`, `1e3`)
  become numbers, `true` and `false` become booleans, `[a, b]` and `{x: 1}`
  become collections, and anything else stays a string.

## Non-goals

- Byte-exact output inside the YAML block.
- Editing any YAML block other than the first one, or `#|` cell options.
- Converting between TOML and YAML.

## Anti-goals

- Changing a single byte outside the YAML block of a Markdown document.
- Changing behaviour for existing TOML usage.

## Approaches

1. **Choose the format by file extension, one tool for all (chosen).**
   tomlkit handles TOML, ruamel.yaml handles YAML, and a splitter cuts the
   first YAML block out of a Markdown document and puts it back afterwards.
   `--format` overrides the guess. The modes and navigation are shared.
2. A separate subcommand or script for YAML. Rejected: you'd have to pick the
   right command per file, and the argument handling would be duplicated.
3. Text-level surgical edits of the YAML. Rejected: fragile for nested keys
   and lists, and byte-exactness inside the block isn't required.

## Design

- **Format detection.** `.toml` → TOML. `.yaml`/`.yml` → YAML.
  `.md`/`.markdown`/`.qmd`/`.Rmd`/`.rmd` → Markdown with front matter.
  `-t`/`--format {toml,yaml,markdown}` overrides this. Unknown extensions fall
  back to TOML, which keeps the current behaviour *(my call)*.
- **Finding the first YAML block** (Pandoc's rule). An opening `---` line
  must be the first line of the file or follow a blank line, and must not be
  followed by a blank line. The block ends at the next line that is `---` or
  `...`. The text before and after it, and the closing delimiter, are kept
  verbatim.
- **No block in the document:** insert `---\n<yaml>---\n\n` at the very top.
  Use the file's line endings *(my call)*.
- **ruamel.yaml setup:** round-trip mode, `preserve_quotes=True`, a large
  `width` so long lines aren't rewrapped, and indentation detected from the
  existing block where feasible, otherwise mapping 2, sequence 4, offset 2
  *(builder's call on the detection details)*.
- **Value parsing.** It becomes format-specific. TOML keeps `tomlkit.value`
  with a string fallback. YAML loads the value as a single YAML 1.2 scalar
  or flow collection, with a string fallback. Under YAML 1.2, words like
  `no` and `on` stay strings. As with TOML today, a version-like `1.10`
  becomes the number 1.1; quote it (`'"1.10"'`) to keep it a string. This
  goes in the README.
- **Code shape.** `edit_toml` is generalized into a context manager that
  picks a handler by format and yields a `MutableMapping`. Handlers: TOML,
  YAML file, Markdown front matter (which wraps the YAML handler). The value
  parser is passed down to the navigation functions instead of
  `make_value` hard-coding tomlkit. The exact mechanism is the builder's
  call. `edit_toml` stays as a thin alias so nothing breaks.
- **CLI.** The default stays `--find pyproject.toml`. YAML files are reached
  with `-f`, or with `-F _quarto.yml`, which then picks YAML by extension.
- **Dependency:** add `ruamel.yaml` via `uv add`.
- **Docs and tests:** README section with Quarto examples. Tests for block
  detection (top-of-file block, `...` terminator, horizontal rule in the
  text, no block), byte-exact preservation of the text around the block,
  comment preservation, number, bool and list parsing, and the CLI with a
  `.qmd` file.

## Left to the builder

The indentation detection heuristic, how the value parser is threaded
through `navigate.py`, and the internal module layout.
