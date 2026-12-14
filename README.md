# TOMLEdit (te): Tiny CLI TOML Manipulator

TOMLEdit is a small command line tool to manipulate individual keys in a TOML file without starting an editor. If nothing else is specified, it works on pyproject.toml in the current or a parent directory.

The idea is that you pass alternating keys and values to te, and it will probably do what you want:

pyproject.toml before:

```toml
[project]
name = "tomledit"
version = "0.1.0"
authors = [{ name = "Thorsten Vitt", email = "thorsten.vitt@uni-wuerzburg.de" }]
requires-python = ">=3.13"
dependencies = ["cyclopts>=3.16.2", "tomlkit>=0.13.2"]
```

Command:

```bash
te project.version 0.2.0 project.readme README.md project.authors '{name = "John Doe", email = "john.doe@example.org"}'
```

pyproject.toml after:

```toml
[project]
name = "tomledit"
version = "0.2.0"
readme = "README.md"
authors = [{ name = "Thorsten Vitt", email = "thorsten.vitt@uni-wuerzburg.de" }, {name = "John Doe", email = "john.doe@example.org"}]
requires-python = ">=3.13"
dependencies = ["cyclopts>=3.16.2", "tomlkit>=0.13.2"]
```

You can also factor out the common prefix `project` from the command using the `-p` (or `--prefix`) option:

```bash
te -p project version 0.2.0 readme README.md authors '{name = "John Doe", email = "john.doe@example.org"}'
```

will have the same effect.

Use `-f filename.toml` to work on _filename.toml_ instead of the nearest _pyproject.toml_ that can be found. Use something like `-F pixi.toml`  to find the nearest _pixi.toml_ in the current or ancestor directory.

By default, _te_ will automatically add to a list if it finds a list at the given key (as with the _authors_ in the example above), and set or add the key in any other case. You can intersperse the key/value arguments with _mode switch_ characters `+`, `++`, `-`, `=`, `@` to modify this behaviour:

| switch | mode | arguments     | description |
|--------|------|---------------|-------------|
| @      | auto | key value ... | If the key points to a list, the value is appended. Otherwise, the entry at the key is set to the value, replacing any existing value. |
| =      | set  | key value ... | The entry at the key is set to the value, replacing any existing value. |
| +      | add  | key value ... | If the key points to a list, the value is appended. If the key does not exist, it is created as a list with the value. If the key exists and is not a list, it is converted to a list and the value is appended. |
| ++      | extend  | key value value ... | like add, but all values up to the next mode switch are added to the key |
| -      | remove| key ...       | The entries at the given keys are removed. If the key points to a list, the value is removed from the list. |

E.g., `te -p tool.ruff fix true + extend-include "*.pyw"` will set _fix_ to true. Additionally, if the _extend-include_ list exists, `"*.pyw"` will be added to it, otherwise a list will be created (due to the `+` mode).

The `++` mode allows you to add many values to a list: e.g., `te ++ tool.ruff.lint.select C4 LOG G PT SIM PTH UP PLC PLR FURB RUFF I` will add all the uppercase rule strings to the list tool.ruff.lint.select.

### Keys

A table’s keys are always strings in TOML. You can use a `.` to access nested tables: `te project.scripts.te tomledit:app` on an empty file will result in this TOML file:

```toml
[project.scripts]
te = "tomledit:app"
```

which corresponds to this JSON structure:

```json
{ "project": { "scripts": { "te": "tomledit:app" } } }
```

If you need a literal `.` in your key, you need to quote the corresponding section of the key. You will probably need additional shell quoting: `te '"foo.bar.baz".quux' 42` will create

```toml
["foo.bar.baz"]
quux = 42
```

### Values

TOMLEdit will make two attempts to parse the value arguments: If an argument parses as a valid TOML fragment, it is used in that form, otherwise the argument will be used as a literal string. Usually, this does what you mean:

```bash
te -f example.toml string example number 42 number 3.0 list '[1, 2, 3]' table '{"bla" = 42}' explicit_string '"1.0"'
```

creates this example.toml:

```toml
string = "example"
number = 3.0
list = [1, 2, 3]
table = {"bla" = 42}
explicit_string = "1.0"
```

Please note that in the last case (`explicit_string`) we needed _two_ pairs of quotes: The outer single quotes are needed for the shell, only the inner double quotes arrive at te (and the TOML parser).

## YAML and Markdown front matter

te also edits YAML files and the YAML metadata block of Markdown documents, e.g. Quarto, Pandoc or R Markdown files. The format is guessed from the file extension:

| extension                            | format                                |
|--------------------------------------|---------------------------------------|
| `.yaml`, `.yml`                      | YAML                                  |
| `.md`, `.markdown`, `.qmd`, `.Rmd`   | Markdown: the first YAML block is edited |
| anything else                        | TOML                                  |

Use `-t` (or `--format`) with `toml`, `yaml` or `markdown` to override the guess.

paper.qmd before:

```markdown
---
title: "My Paper"  # working title
format:
  html:
    toc: true
---

Some text.
```

Command:

```bash
te -f paper.qmd format.html.toc false fig-width 6.5 + bibliography refs.bib
```

paper.qmd after:

```markdown
---
title: "My Paper"  # working title
format:
  html:
    toc: false
fig-width: 6.5
bibliography:
  - refs.bib
---

Some text.
```

Only the first YAML block is touched: a block starts with a `---` line at the top of the document or after a blank line, and ends with a `---` or `...` line (as in Pandoc). Everything outside it stays exactly as it is. If there is no such block, a new one is added at the top. Within the block, comments, quoting and indentation are kept as far as possible.

For `_quarto.yml`, use `-F` to find it in a parent directory: `te -F _quarto.yml -p book title "My Book"`.

In YAML, values are parsed as YAML scalars or flow collections: `6.5` is a number, `true` a boolean, `[a, b]` a list and `{x: 1}` a mapping. Anything else, including text with a colon like `Part 1: Basics`, is a string. As in TOML, a version number like `1.10` would become the number 1.1, so quote it: `te -f _quarto.yml version '"1.10"'`.
