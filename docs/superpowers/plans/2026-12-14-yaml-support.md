# YAML and Front Matter Support Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Let `te` edit plain YAML files and the first YAML block of Markdown/Quarto documents with the existing modes.

**Architecture:** A new `formats.py` defines a `Codec` per format (TOML, YAML, Markdown front matter). Each codec turns text into a `MutableMapping`, turns it back into text, and parses a command-line value. `files.edit_document` picks the codec by extension or `--format`. The navigation functions take the codec's value parser instead of hard-coding tomlkit.

**Tech Stack:** Python 3.13, tomlkit, ruamel.yaml 0.19 (round-trip mode), cyclopts, pytest, uv.

**Spec:** `docs/superpowers/specs/2026-12-14-yaml-support-design.md`

## Global Constraints

- Text outside the first YAML block of a Markdown document is preserved byte for byte, including `\r\n` line endings.
- Existing TOML behaviour is unchanged; unknown extensions are treated as TOML.
- Extensions: `.toml` → toml; `.yaml`, `.yml` → yaml; `.md`, `.markdown`, `.qmd`, `.Rmd`, `.rmd` → markdown.
- YAML values: YAML 1.2; scalars and flow collections (`[…]`, `{…}`) only, everything else stays a string.
- ruamel setup: `preserve_quotes = True`, `width = 4096`, indentation detected, defaults mapping 2, sequence 4, offset 2.
- All files are read and written with `newline=""`.
- ruff-clean under the project's config; type hints everywhere.

## Review Focus

- A `---` horizontal rule in the body (blank line after it) must not be taken as front matter → test in Task 3.
- A `---…---` pair whose content is not a mapping (e.g. a plain paragraph) is not metadata; the search continues → test in Task 3.
- A value like `Title: subtitle` must stay the string, not become a mapping → test in Task 1.
- CRLF documents keep CRLF everywhere, including in the rewritten block → test in Task 3.
- A Markdown file with no YAML block and no changes must be written back unchanged → test in Task 3.

---

### Task 1: Format-specific value parsing

**Files:**
- Create: `src/tomledit/formats.py`
- Modify: `src/tomledit/navigate.py` (`make_value`, `set_value`, `add_value`, `set_or_add`)
- Modify: `src/tomledit/commands.py` (`apply_commands`)
- Test: `tests/test_formats.py`, `tests/test_commands.py`

**Interfaces:**
- Produces: `ValueParser = Callable[[str], Any]`; `parse_toml_value(text: str) -> Any`; `parse_yaml_value(text: str) -> Any` in `formats.py`.
- Produces: `set_value`, `add_value` and `set_or_add` gain the keyword `parse: ValueParser = parse_toml_value`; `apply_commands(root, args, mode="@", *, parse: ValueParser = parse_toml_value)`. `make_value` stays as an alias of `parse_toml_value`.

- [ ] **Step 1: Write failing tests** `test_parse_yaml_value` (parametrized): `"6.5"→6.5`, `"42"→42`, `"1e3"→1000.0`, `"true"→True`, `"no"→"no"`, `"[a, b]"→["a","b"]`, `"{x: 1}"→{"x":1}`, `"Title: subtitle"→"Title: subtitle"`, `"- x"→"- x"`, `"#x"→"#x"`, `""→""`, `"null"→None`, `"foo: ["→"foo: ["`. Also `test_apply_commands_with_yaml_parser`: `apply_commands({}, ["a", "1.5", "b", "x: y"], parse=parse_yaml_value)` gives `{"a": 1.5, "b": "x: y"}`.
- [ ] **Step 2:** Run `uv run pytest tests/test_formats.py -q` → fails on the import.
- [ ] **Step 3: Implement.** `parse_yaml_value` loads with a round-trip `YAML()`. A collection result is accepted only when the stripped text starts with `[` or `{`. `None` is accepted only for `null`, `Null`, `NULL` and `~`. A `YAMLError` falls back to the text. Thread `parse` through.
- [ ] **Step 4:** `uv run pytest -q` → all pass.
- [ ] **Step 5:** Commit `feat: format-specific value parsing`.

### Task 2: TOML and YAML codecs

**Files:**
- Modify: `src/tomledit/formats.py`
- Test: `tests/test_formats.py`

**Interfaces:**
- Produces: `class Codec(Protocol)` with `loads(self, text: str) -> MutableMapping[str, Any]`, `dumps(self, doc: MutableMapping[str, Any]) -> str` and `parse_value: ValueParser`; `TomlCodec`, `YamlCodec`. `YamlCodec` is stateful: `dumps` reuses the indentation detected in `loads`.

- [ ] **Step 1: Write failing tests.** `test_yaml_roundtrip_keeps_comments_and_quotes`: load `'title: "My Paper"   # the title\nformat:\n  html:\n    toc: true\n'`, set `toc` to False, and assert the dump is `'title: "My Paper"   # the title\nformat:\n  html:\n    toc: false\n'`. `test_yaml_keeps_sequence_indent` (parametrized over `"a:\n- x\n"` and `"a:\n  - x\n"`): append `y` and assert the new item uses the same indent. `test_yaml_default_indent`: loads `""`, set `a=["x"]`, dump is `"a:\n  - x\n"`. `test_toml_codec_roundtrip`.
- [ ] **Step 2:** Run → fails.
- [ ] **Step 3: Implement.** Indentation heuristic over the non-blank, non-comment lines. For each line whose predecessor ends with `:`, `d = indent(line) - indent(prev)`. If the line starts with `- `, the minimum such `d` (≥ 0) is the offset. Otherwise the minimum positive `d` is the mapping indent. Then `sequence = offset + 2`; fall back to the defaults. Call `yaml.indent(mapping=…, sequence=…, offset=…)`. `loads` of empty or `None` content returns `CommentedMap()`.
- [ ] **Step 4:** Run → pass.
- [ ] **Step 5:** Commit `feat: TOML and YAML codecs`.

### Task 3: Markdown front matter codec

**Files:**
- Modify: `src/tomledit/formats.py`
- Test: `tests/test_formats.py`

**Interfaces:**
- Produces: `MarkdownCodec` (a `Codec`) and `split_front_matter(text: str) -> tuple[str, str, str] | None`, returning (prefix including the opening `---` line, YAML body, suffix starting with the closing delimiter line).

- [ ] **Step 1: Write failing tests**, each asserting the exact output text:
  - top block with `...` terminator, body with headings and a later `---\n\n` rule: the key changes and everything else is identical;
  - the rule `\n---\n\ntext\n` is not a block;
  - `para\n\n---\nJust text\n---\n` (scalar content) is skipped, and no block is found;
  - a block after a paragraph (`intro\n\n---\na: 1\n---\n`) is found;
  - CRLF document: the output uses CRLF everywhere;
  - no block: setting `title=x` prepends `---\ntitle: x\n---\n\n`; with no change, the output equals the input.
- [ ] **Step 2:** Run → fails.
- [ ] **Step 3: Implement.** Pandoc rule: the opening line `.rstrip() == "---"`, at index 0 or after a blank line, and the next line is non-blank. The closing line is the first later line whose `.rstrip()` is `---` or `...`. The candidate counts only if the body loads as a mapping, `None` or empty. `MarkdownCodec` delegates to a `YamlCodec` and converts the dumped block to the newline of the opening line.
- [ ] **Step 4:** Run → pass.
- [ ] **Step 5:** Commit `feat: Markdown front matter codec`.

### Task 4: File handling, CLI and docs

**Files:**
- Modify: `src/tomledit/files.py`, `src/tomledit/__init__.py`, `README.md`
- Test: `tests/test_files.py`, `tests/test_cli.py`

**Interfaces:**
- Consumes: the codecs from Tasks 2–3, `apply_commands(..., parse=)`.
- Produces: `Format = Literal["toml", "yaml", "markdown"]`; `detect_format(path: Path) -> Format`; `codec_for(fmt: Format) -> Codec`; `class edit_document(filename: str | Path | None, *, format: Format | None = None, backup: bool = False)` with a `codec` attribute, yielding the mapping; `edit_toml(filename, backup=False)` returns `edit_document(..., format="toml", ...)`. CLI option `-t/--format`.

- [ ] **Step 1: Write failing tests.** `test_detect_format` (parametrized, including `x.Rmd` → markdown and `x.cfg` → toml). `test_cli_edits_qmd_front_matter`: a `.qmd` file with front matter, a comment and a body; run `te -f paper.qmd format.html.toc false + bibliography refs.bib`; assert the exact text. `test_cli_format_override`: a `.txt` file holding YAML, with `-t yaml`. `test_edit_document_backup_yaml`.
- [ ] **Step 2:** Run → fails.
- [ ] **Step 3: Implement.** Read and write with `newline=""`. The CLI passes `parse=ctx.codec.parse_value` to `apply_commands`.
- [ ] **Step 4:** `uv run pytest -q && uvx ruff check && uvx ruff format --check` → all clean.
- [ ] **Step 5:** README section "YAML and Markdown front matter" with a Quarto example and the `'"1.10"'` quoting note.
- [ ] **Step 6:** Commit `feat: YAML and Markdown front matter support in CLI`.
