"""The direct dependencies of a Python project (spec SP4b2 §5.8)."""

from __future__ import annotations

from pathlib import Path
from typing import Callable, Dict, Optional

import pytest

from aw import pydeps

PYPROJECT = '''[project]
name = "x"
dependencies = [
  "requests>=2.0",  # http
  "Flask_Login[extra]==1.0; python_version > '3'",
]

[project.optional-dependencies]
dev = ["pytest>=7", "black"]

[tool.other]
dependencies = ["not-this"]
'''


def reader(files: Dict[str, str]) -> Callable[[str], Optional[str]]:
    def read(path: str) -> Optional[str]:
        return files.get(path)

    return read


def test_pydeps_pyproject_multiline_array() -> None:
    found, bad = pydeps.direct(reader({"pyproject.toml": PYPROJECT}), ["pyproject.toml"])
    assert found == {"requests": ">=2.0", "flask-login": "==1.0", "pytest": ">=7", "black": ""} and bad == []


def test_pydeps_requirements_skips_options() -> None:
    text = "# c\n-r other.txt\nnumpy==1.2  # pinned\n-e .\n\n--index-url https://x\nrich \\\n  --hash=sha256:abc\n"
    found, bad = pydeps.direct(reader({"sub/requirements-dev.txt": text}), ["sub/requirements-dev.txt", "uv.lock", "poetry.lock"])
    assert found == {"numpy": "==1.2", "rich": ""} and bad == []


def test_pydeps_unreadable_reported() -> None:
    files = {"requirements.txt": "git+https://example.com/x.git\nok==1\n", "pyproject.toml": '[project]\ndependencies = "oops"\n'}
    found, bad = pydeps.direct(reader(files), ["requirements.txt", "pyproject.toml", "requirements-b.txt"])
    assert found == {"ok": "==1"} and len(bad) == 3
    assert any("requirements-b.txt" in b for b in bad) and any("pyproject.toml" in b for b in bad)


def test_canonical_names() -> None:
    assert pydeps.canonical("Flask_Login") == "flask-login" and pydeps.canonical("a.b__c") == "a-b-c"


def test_deplist_writes_the_contract_of_the_current_tree(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from aw import deps
    from aw.cli import main

    (tmp_path / "requirements.txt").write_text("Flask>=2\nrequests==2.0  # comment\n", encoding="utf-8")
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "requirements-dev.txt").write_text("pytest\n", encoding="utf-8")
    (tmp_path / "node_modules").mkdir()
    (tmp_path / "node_modules" / "requirements.txt").write_text("skipped\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    assert main(["deplist", "list.json"]) == 0  # no git repo needed: it runs in a tree git never made
    found = deps.read((tmp_path / "list.json").read_bytes())
    assert [(d.ecosystem, d.name, d.version, d.direct, d.pinned) for d in found] == [
        ("pypi", "flask", ">=2", True, False),
        ("pypi", "pytest", "", True, False),
        ("pypi", "requests", "==2.0", True, False),
    ]


def test_deplist_says_what_it_could_not_read(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    from aw.cli import main

    (tmp_path / "pyproject.toml").write_text("[project]\ndependencies = [\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    assert main(["deplist", "list.json"]) == 1
    assert "pyproject.toml" in capsys.readouterr().err


def test_deplist_lists_a_requirement_it_cannot_read_by_its_text(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A dependency by url is not a registry package: it is listed as it is written, so it is new (and judged) only when
    the change adds it, as before the contract."""
    from aw import deps
    from aw.cli import main

    (tmp_path / "requirements.txt").write_text("git+https://example.com/x.git\nflask>=2\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    assert main(["deplist", "list.json"]) == 0
    found = deps.read((tmp_path / "list.json").read_bytes())
    assert [(d.name, d.direct) for d in found] == [("flask", True), ("git+https://example.com/x.git", True)]
