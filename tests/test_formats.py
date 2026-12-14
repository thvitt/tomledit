import pytest

from tomledit.commands import apply_commands
from tomledit.formats import TomlCodec, YamlCodec, parse_yaml_value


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
def test_parse_yaml_value(text, expected):
    assert parse_yaml_value(text) == expected


def test_apply_commands_with_yaml_parser():
    root = {}
    apply_commands(root, ["a", "1.5", "b", "x: y"], parse=parse_yaml_value)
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
