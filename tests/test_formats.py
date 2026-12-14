import pytest

from tomledit.commands import apply_commands
from tomledit.formats import parse_yaml_value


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
