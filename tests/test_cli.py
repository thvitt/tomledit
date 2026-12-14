from tomledit import app


def test_cli_with_prefix(tmp_path):
    file = tmp_path / "pyproject.toml"
    file.write_text('[project]\nname = "x"\n')
    app(["-f", str(file), "-p", "tool.ruff", "line-length", "100"])
    assert (
        file.read_text() == '[project]\nname = "x"\n\n[tool.ruff]\nline-length = 100\n'
    )


def test_cli_finds_file_in_parents(tmp_path, monkeypatch):
    (tmp_path / "pyproject.toml").write_text("")
    subdir = tmp_path / "sub"
    subdir.mkdir()
    monkeypatch.chdir(subdir)
    app(["+", "deps", "rich"])
    assert (tmp_path / "pyproject.toml").read_text() == 'deps = ["rich"]\n'
