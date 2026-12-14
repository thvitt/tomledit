import pytest

from tomledit.commands import apply_commands
from tomledit.formats import MarkdownCodec, TomlCodec, YamlCodec


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("6.5", 6.5),
        ("42", 42),
        ("1e3", 1000.0),
        ("true", True),
        ("no", "no"),
        ("[a, b]", ["a", "b"]),
        ("{x: 1}", {"x": 1}),
        ("Title: subtitle", "Title: subtitle"),
        ("- x", "- x"),
        ("#x", "#x"),
        ("", ""),
        ("null", None),
        ("foo: [", "foo: ["),
    ],
)
def test_yaml_parse_value(text, expected):
    assert YamlCodec.parse_value(text) == expected


def test_apply_commands_with_yaml_parser():
    root = {}
    apply_commands(root, ["a", "1.5", "b", "x: y"], parse=YamlCodec.parse_value)
    assert root == {"a": 1.5, "b": "x: y"}


def test_yaml_roundtrip_keeps_comments_and_quotes():
    codec = YamlCodec()
    doc = codec.loads(
        'title: "My Paper"   # the title\nformat:\n  html:\n    toc: true\n'
    )
    doc["format"]["html"]["toc"] = False
    assert codec.dumps(doc) == (
        'title: "My Paper"   # the title\nformat:\n  html:\n    toc: false\n'
    )


@pytest.mark.parametrize("indent", ["", "  ", "    "])
def test_yaml_keeps_sequence_indent(indent):
    codec = YamlCodec()
    doc = codec.loads(f"a:\n{indent}- x\nb:\n  c: 1\n")
    doc["a"].append("y")
    doc["b"]["d"] = 2
    assert codec.dumps(doc) == f"a:\n{indent}- x\n{indent}- y\nb:\n  c: 1\n  d: 2\n"


def test_yaml_keeps_mapping_indent():
    codec = YamlCodec()
    doc = codec.loads("a:\n    b: 1\n")
    doc["a"]["c"] = 2
    assert codec.dumps(doc) == "a:\n    b: 1\n    c: 2\n"


def test_yaml_default_indent():
    codec = YamlCodec()
    doc = codec.loads("")
    doc["a"] = ["x"]
    doc["b"] = {"c": 1}
    assert codec.dumps(doc) == "a:\n  - x\nb:\n  c: 1\n"


def test_toml_codec_roundtrip():
    codec = TomlCodec()
    doc = codec.loads("# comment\na = 1  # inline\n")
    doc["b"] = codec.parse_value("[1, 2]")
    assert codec.dumps(doc) == "# comment\na = 1  # inline\nb = [1, 2]\n"


def test_yaml_sequence_of_mappings():
    codec = YamlCodec()
    text = "author:\n  - name: A\n    affiliations:\n      - X\n"
    doc = codec.loads(text)
    doc["author"].append(codec.parse_value("{name: B}"))
    doc["author"][0]["affiliations"].append("Y")
    assert codec.dumps(doc) == (
        "author:\n  - name: A\n    affiliations:\n      - X\n      - Y\n  - {name: B}\n"
    )


def edit_markdown(text: str, **values: str) -> str:
    codec = MarkdownCodec()
    doc = codec.loads(text)
    for key, value in values.items():
        doc[key] = codec.parse_value(value)
    return codec.dumps(doc)


QMD = """\
---
title: "Paper"  # keep me
toc: true
...

# Heading

Some *text*   with trailing spaces<SP>

---

More text after a rule.

---
not: metadata
---
""".replace("<SP>", "   ")


def test_markdown_edits_only_first_block():
    assert edit_markdown(QMD, toc="false") == QMD.replace("toc: true", "toc: false")


def test_markdown_rule_is_not_a_block():
    text = "intro\n\n---\n\ntext\n"
    assert MarkdownCodec.split_front_matter(text) is None


def test_markdown_skips_block_without_mapping():
    text = "para\n\n---\nJust text\n---\n"
    assert MarkdownCodec.split_front_matter(text) is None


def test_markdown_finds_block_after_paragraph():
    text = "intro\n\n---\na: 1\n---\nrest\n"
    assert MarkdownCodec.split_front_matter(text) == (
        "intro\n\n---\n",
        "a: 1\n",
        "---\nrest\n",
    )
    assert edit_markdown(text, a="2") == "intro\n\n---\na: 2\n---\nrest\n"


def test_markdown_keeps_crlf():
    text = "---\r\na: 1\r\nb:\r\n  - x\r\n---\r\n\r\nBody\r\n"
    assert edit_markdown(text, a="2", c="3") == (
        "---\r\na: 2\r\nb:\r\n  - x\r\nc: 3\r\n---\r\n\r\nBody\r\n"
    )


def test_markdown_without_block_gets_one_prepended():
    text = "# Title\n\nBody\n"
    assert edit_markdown(text, title="x") == "---\ntitle: x\n---\n\n# Title\n\nBody\n"


def test_markdown_without_block_and_changes_is_unchanged():
    text = "# Title\n\n---\n\nBody\n"
    assert edit_markdown(text) == text


def test_markdown_empty_file():
    assert edit_markdown("", title="x") == "---\ntitle: x\n---\n\n"


def test_yaml_keeps_document_start_marker():
    codec = YamlCodec()
    doc = codec.loads("# header\n---\na: 1\n")
    doc["b"] = 2
    assert codec.dumps(doc) == "# header\n---\na: 1\nb: 2\n"


@pytest.mark.parametrize(
    ("values", "expected"),
    [
        ({}, "---\n# draft: true\n---\nBody\n"),
        ({"a": "1"}, "---\n# draft: true\na: 1\n---\nBody\n"),
    ],
)
def test_markdown_keeps_comment_only_block(values, expected):
    assert edit_markdown("---\n# draft: true\n---\nBody\n", **values) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [("1", 1), ("{a = 1}", {"a": 1}), ("not toml", "not toml")],
)
def test_toml_parse_value(text, expected):
    assert TomlCodec.parse_value(text) == expected
