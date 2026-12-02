"""JUnit reports (spec SP3c §5.3): a test is `<classname>::<name>`; the worst status of a name wins."""

from __future__ import annotations

from pathlib import Path

import pytest

from aw import junit

REPORT = """<?xml version="1.0"?>
<testsuites><testsuite name="s" tests="4">
<testcase classname="tests.test_a" name="test_ok"/>
<testcase classname="tests.test_a" name="test_bad"><failure message="x"/></testcase>
<testcase classname="tests.test_a" name="test_boom"><error message="x"/></testcase>
<testcase classname="tests.test_a" name="test_skip"><skipped/></testcase>
</testsuite></testsuites>
"""


def write(path: Path, text: str) -> Path:
    path.write_text(text, encoding="utf-8")
    return path


def test_junit_reads_each_status(tmp_path: Path) -> None:
    assert junit.read(write(tmp_path / "r.xml", REPORT)) == {
        "tests.test_a::test_ok": "passed",
        "tests.test_a::test_bad": "failure",
        "tests.test_a::test_boom": "error",
        "tests.test_a::test_skip": "skipped",
    }


def test_junit_worst_status_wins(tmp_path: Path) -> None:
    text = (
        '<testsuite><testcase classname="c" name="t"/><testcase classname="c" name="t"><failure/></testcase>'
        '<testcase classname="c" name="t"/></testsuite>'
    )
    assert junit.read(write(tmp_path / "r.xml", text)) == {"c::t": "failure"}


def test_junit_name_without_classname(tmp_path: Path) -> None:
    assert junit.read(write(tmp_path / "r.xml", '<testsuite><testcase name="t"/></testsuite>')) == {"::t": "passed"}


@pytest.mark.parametrize("text", ["not xml", "<html/>", ""])
def test_junit_rejects_what_is_not_a_report(tmp_path: Path, text: str) -> None:
    with pytest.raises(junit.JunitError):
        junit.read(write(tmp_path / "r.xml", text))


def test_junit_rejects_a_missing_file(tmp_path: Path) -> None:
    with pytest.raises(junit.JunitError):
        junit.read(tmp_path / "none.xml")
