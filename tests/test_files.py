from pathlib import Path

import pytest
import tomlkit

from tomledit.files import detect_format, edit_document, edit_toml, find_in_parents


def test_find_in_parents_finds_file_in_ancestor(tmp_path, monkeypatch):
    (tmp_path / "target.toml").touch()
    nested = tmp_path / "a" / "b"
    nested.mkdir(parents=True)
    monkeypatch.chdir(nested)
    assert find_in_parents("target.toml") == tmp_path / "target.toml"


def test_find_in_parents_falls_back_to_bare_name(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert str(find_in_parents("does-not-exist-anywhere.toml")) == (
        "does-not-exist-anywhere.toml"
    )


def test_edit_toml_preserves_formatting_and_comments(tmp_path):
    file = tmp_path / "x.toml"
    file.write_text("# comment\na = 1  # inline\n")
    with edit_toml(file) as doc:
        doc["b"] = 2
    assert file.read_text() == "# comment\na = 1  # inline\nb = 2\n"


def test_edit_toml_creates_missing_file(tmp_path):
    file = tmp_path / "new.toml"
    with edit_toml(str(file)) as doc:
        doc["a"] = "b"
    assert tomlkit.parse(file.read_text()) == {"a": "b"}


def test_edit_toml_backup(tmp_path):
    file = tmp_path / "x.toml"
    file.write_text("a = 1\n")
    (tmp_path / "x.toml~").write_text("stale\n")
    with edit_toml(file, backup=True) as doc:
        doc["a"] = 2
    assert (tmp_path / "x.toml~").read_text() == "a = 1\n"
    assert file.read_text() == "a = 2\n"


def test_edit_toml_without_backup_creates_no_backup(tmp_path):
    file = tmp_path / "x.toml"
    file.write_text("a = 1\n")
    with edit_toml(file) as doc:
        doc["a"] = 2
    assert not (tmp_path / "x.toml~").exists()


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("pyproject.toml", "toml"),
        ("_quarto.yml", "yaml"),
        ("x.yaml", "yaml"),
        ("x.md", "markdown"),
        ("x.markdown", "markdown"),
        ("x.qmd", "markdown"),
        ("x.Rmd", "markdown"),
        ("x.rmd", "markdown"),
        ("x.cfg", "toml"),
    ],
)
def test_detect_format(name, expected):
    assert detect_format(Path(name)) == expected


def test_edit_document_backup_yaml(tmp_path):
    file = tmp_path / "x.yml"
    file.write_text("a: 1  # c\n")
    with edit_document(file, backup=True) as doc:
        doc["a"] = 2
    assert (tmp_path / "x.yml~").read_text() == "a: 1  # c\n"
    assert file.read_text() == "a: 2  # c\n"
