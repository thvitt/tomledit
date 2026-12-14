import pytest

from tomledit.navigate import (
    IntermediateNoMappingError,
    NoMappingError,
    add_value,
    del_key,
    format_key,
    get_mapping,
    make_value,
    parse_key,
    set_or_add,
    set_value,
)


def test_get_mapping_empty():
    root = {}
    key = []
    result = get_mapping(root, key)
    assert result is root


def test_get_mapping_single_key():
    root = {}
    key = ["a"]
    result = get_mapping(root, key)
    assert result == {}
    assert "a" in root
    assert isinstance(root["a"], dict)


def test_get_mapping_nested_keys():
    root = {"a": {}}
    key = ["a", "b", "c"]
    result = get_mapping(root, key)
    assert result == {}
    assert "b" in root["a"]
    assert isinstance(root["a"]["b"], dict)
    assert "c" in root["a"]["b"]
    assert isinstance(root["a"]["b"]["c"], dict)


def test_get_mapping_existing_path():
    root = {"a": {"b": {"c": {}}}}
    key = ["a", "b", "c", "d"]
    result = get_mapping(root, key)
    assert result == {}
    assert "d" in root["a"]["b"]["c"]
    assert isinstance(root["a"]["b"]["c"]["d"], dict)


def test_get_mapping_non_mapping_type():
    root = {"a": "not_a_dict"}
    key = ["a", "b"]
    with pytest.raises(IntermediateNoMappingError):
        get_mapping(root, key)


def test_get_mapping_non_existent_key():
    root = {}
    key = ["x", "y"]
    result = get_mapping(root, key)
    assert result == {}
    assert "x" in root
    assert isinstance(root["x"], dict)
    assert "y" in root["x"]
    assert isinstance(root["x"]["y"], dict)


def test_set_value():
    root = {}
    key = ["a", "b", "c"]
    value = "test_value"

    set_value(root, key, value)

    assert root["a"]["b"]["c"] == value


def test_add_value_to_list():
    root = {"a": ["b", "c"]}
    add_value(root, ["a"], "d")
    assert root["a"] == ["b", "c", "d"]


def test_add_value_to_value():
    root = {"a": {"b": {"c": "existing_value"}}}
    key = ["a", "b", "c"]
    value = "new_value"
    add_value(root, key, value)
    assert root["a"]["b"]["c"] == ["existing_value", value]


def test_add_value_new_list():
    root = {}
    key = ["a", "b"]
    value = "new_value"
    add_value(root, key, value)
    assert root["a"]["b"] == [value]


@pytest.mark.parametrize(
    ("src", "expected"),
    [
        ("foo", ["foo"]),
        ("foo.bar", ["foo", "bar"]),
        ('foo."bar.baz".quux', ["foo", "bar.baz", "quux"]),
        ("foo . bar", ["foo", "bar"]),
    ],
)
def test_parse_key(src, expected):
    assert parse_key(src) == expected


@pytest.mark.parametrize(
    ("key", "expected"),
    [
        (["foo", "bar-baz_1"], "foo.bar-baz_1"),
        (["foo", "bar.baz"], 'foo."bar.baz"'),
        (["with space"], '"with space"'),
    ],
)
def test_format_key_roundtrips(key, expected):
    assert format_key(key) == expected
    assert parse_key(expected) == key


def test_make_value_parses_toml_or_falls_back_to_string():
    assert make_value("1") == 1
    assert make_value("{a = 1}") == {"a": 1}
    assert make_value("not toml") == "not toml"


def test_set_or_add_appends_to_list():
    root = {"a": {"b": [1]}}
    set_or_add(root, ["a", "b"], "2")
    assert root["a"]["b"] == [1, 2]


def test_set_or_add_sets_scalar():
    root = {"a": {"b": 1}}
    set_or_add(root, ["a", "b"], "2")
    assert root == {"a": {"b": 2}}


def test_set_value_through_scalar_raises():
    root = {"a": 1}
    with pytest.raises(NoMappingError):
        set_value(root, ["a", "b"], "x")


def test_del_key():
    root = {"a": {"b": 1, "c": 2}}
    del_key(root, ["a", "b"])
    assert root == {"a": {"c": 2}}


def test_del_missing_key_raises():
    with pytest.raises(NoMappingError):
        del_key({"a": {}}, ["a", "b"])
