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


def test_cli_edits_qmd_front_matter(tmp_path):
    file = tmp_path / "paper.qmd"
    file.write_text(
        "---\n"
        "title: 'Paper'  # working title\n"
        "format:\n"
        "  html:\n"
        "    toc: true\n"
        "---\n"
        "\n"
        "Text\n"
        "\n"
        "---\n"
        "\n"
        "```{python}\n"
        "#| echo: false\n"
        "```\n"
    )
    app(
        [
            "-f",
            str(file),
            "format.html.toc",
            "false",
            "fig-width",
            "6.5",
            "+",
            "bibliography",
            "refs.bib",
        ]
    )
    assert file.read_text() == (
        "---\n"
        "title: 'Paper'  # working title\n"
        "format:\n"
        "  html:\n"
        "    toc: false\n"
        "fig-width: 6.5\n"
        "bibliography:\n"
        "  - refs.bib\n"
        "---\n"
        "\n"
        "Text\n"
        "\n"
        "---\n"
        "\n"
        "```{python}\n"
        "#| echo: false\n"
        "```\n"
    )


def test_cli_format_override(tmp_path):
    file = tmp_path / "settings.txt"
    file.write_text("a:\n    b: 1\n")
    app(["-f", str(file), "-t", "yaml", "a.c", "[1, 2]"])
    assert file.read_text() == "a:\n    b: 1\n    c: [1, 2]\n"


def test_cli_finds_yaml_by_name(tmp_path, monkeypatch):
    (tmp_path / "_quarto.yml").write_text("project:\n  type: book\n")
    monkeypatch.chdir(tmp_path)
    app(["-F", "_quarto.yml", "-p", "book", "title", "My Book"])
    assert (tmp_path / "_quarto.yml").read_text() == (
        "project:\n  type: book\nbook:\n  title: My Book\n"
    )
