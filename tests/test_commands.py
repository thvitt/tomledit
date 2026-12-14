import pytest
import tomlkit

from tomledit.commands import apply_commands


@pytest.fixture
def doc():
    return tomlkit.parse('name = "x"\nlist = ["a"]\n[tool.sub]\nflag = true\n')


def test_auto_mode_sets_scalar_and_appends_to_list(doc):
    apply_commands(doc, ["name", "y", "list", "b"])
    assert doc["name"] == "y"
    assert doc["list"] == ["a", "b"]


def test_values_are_parsed_as_toml(doc):
    apply_commands(doc, ["number", "42", "flag", "false", "arr", "[1, 2]"])
    assert {k: doc[k] for k in ("number", "flag", "arr")} == {
        "number": 42,
        "flag": False,
        "arr": [1, 2],
    }


def test_set_mode_replaces_list(doc):
    apply_commands(doc, ["=", "list", "b"])
    assert doc["list"] == "b"


def test_add_mode_converts_scalar_to_list(doc):
    apply_commands(doc, ["+", "name", "y", "new", "z"])
    assert doc["name"] == ["x", "y"]
    assert doc["new"] == ["z"]


def test_extend_mode_consumes_values_until_next_switch(doc):
    apply_commands(doc, ["++", "list", "b", "c", "d", "=", "name", "y"])
    assert doc["list"] == ["a", "b", "c", "d"]
    assert doc["name"] == "y"


def test_remove_mode_deletes_keys(doc):
    apply_commands(doc, ["-", "name", "tool.sub.flag"])
    assert "name" not in doc
    assert "flag" not in doc["tool"]["sub"]


def test_dotted_keys_create_nested_tables(doc):
    apply_commands(doc, ['tool.other."dotted.key"', "v"])
    assert doc["tool"]["other"]["dotted.key"] == "v"


def test_missing_value_is_logged_and_stops(doc, caplog):
    apply_commands(doc, ["name"])
    assert doc["name"] == "x"
    assert "no more arguments" in caplog.text


def test_type_error_is_logged_and_processing_continues(doc, caplog):
    apply_commands(doc, ["name.sub", "v", "other", "w"])
    assert "Cannot set or append" in caplog.text
    assert doc["other"] == "w"
