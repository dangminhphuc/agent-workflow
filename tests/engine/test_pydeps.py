"""The direct dependencies of a Python project (spec SP4b2 §5.8)."""

from __future__ import annotations

from typing import Callable, Dict, Optional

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
