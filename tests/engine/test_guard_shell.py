"""Spec SP5a §5.1.1: what a shell command may be, judged from its text alone."""

from __future__ import annotations

import pytest

from aw.guard import Allow, Deny, Rewrite, shell_rule

NO_DIFF = "--no-textconv --no-ext-diff"


@pytest.mark.parametrize(
    "command",
    [
        "aw next",
        "aw run -- pytest -k x",
        "python3 aw/aw.py save change.md",
        "python aw/aw.py next",
        "git status",
        "git log --format='%h|%s'",
        'git log --format="%h;%s" ' + NO_DIFF,
    ],
)
def test_allowed(command: str) -> None:
    assert not isinstance(shell_rule(command), Deny), command


def test_allowed_unchanged() -> None:
    assert shell_rule("aw next") == Allow()
    assert shell_rule("git status") == Allow()
    assert shell_rule("git diff %s a" % NO_DIFF) == Allow()


def test_rewrites_diff_flags() -> None:
    assert shell_rule("git diff") == Rewrite("git diff " + NO_DIFF)
    assert shell_rule("git show HEAD") == Rewrite("git show %s HEAD" % NO_DIFF)
    assert shell_rule("git log --format='%h|%s'") == Rewrite("git log %s '--format=%%h|%%s'" % NO_DIFF)
    assert shell_rule("git diff --no-textconv") == Rewrite("git diff --no-ext-diff --no-textconv")


@pytest.mark.parametrize(
    "command",
    [
        "git log; rm x",
        "aw next && rm x",
        "aw next | tee f",
        "aw next & ",
        "echo $(id)",
        "aw next > f",
        "aw next < f",
        "aw next `id`",
        'aw run -- echo "$HOME"',
        'aw run -- echo "`id`"',
        "aw next\nrm x",
        "aw next (x)",
        "git -c x=y diff",
        "git -C .. status",
        "git diff --output=f",
        "git diff --output f",
        "git diff -o f",
        "git diff --ext-diff",
        "git log --textconv",
        "git diff --textconv=x",
        "git push",
        "git status; ",
        "rm a",
        "find . -delete",
        "sed -i s/a/b/ f",
        "awk 1 f",
        "less f",
        "rg --pre x y",
        "file -C -m f",
        "cat f > g",
        "ls | xargs rm",
        "cat $HOME/f",
        "cd ..",
        "/usr/bin/aw next",
        "python3 /tmp/aw.py next",
        "python3 aw/aw.py/../x.py",
        "X=1 aw next",
        "aw next 'unclosed",
        'aw next "unclosed',
        "",
        "   ",
    ],
)
def test_denied(command: str) -> None:
    assert isinstance(shell_rule(command), Deny), command


def test_reasons_point_to_the_right_way() -> None:
    assert "tool đọc" in _reason("sed -n 1p f")
    assert "aw run -- " in _reason("pytest")
    assert "không đổi thư mục" in _reason("cd ..")
    assert "toán tử" in _reason("git log; rm x")


def test_reason_never_echoes_a_secret() -> None:
    secret = "AKIA" + "ABCDEFGHIJKLMNOP"
    assert secret not in _reason("echo " + secret)


def _reason(command: str) -> str:
    d = shell_rule(command)
    assert isinstance(d, Deny)
    return d.reason


@pytest.mark.parametrize(
    "command",
    [
        "aw person --format claude",
        "python3 aw/aw.py person --format claude",
        "python aw/aw.py  person",
        "aw -- person --format claude",
    ],
)
def test_the_agent_cannot_speak_for_the_person(command: str) -> None:
    found = shell_rule(command)
    assert isinstance(found, Deny) and "chỉ hook gọi" in found.reason


@pytest.mark.parametrize("command", ["aw publish", "python3 aw/aw.py publish", "aw forge github", "python aw/aw.py  forge github", "aw -- publish"])
def test_the_agent_cannot_push_or_open_a_pull_request(command: str) -> None:
    found = shell_rule(command)
    assert isinstance(found, Deny) and "người" in found.reason


@pytest.mark.parametrize(
    "command", ["aw merge", "python3 aw/aw.py merge", "aw -- merge", "aw forge github-merge", "git push origin HEAD:main", "git merge main"]
)
def test_the_agent_cannot_merge(command: str) -> None:
    found = shell_rule(command)
    assert isinstance(found, Deny) and "người" in found.reason


def test_other_commands_that_only_mention_it_are_free() -> None:
    assert isinstance(shell_rule("python3 aw/aw.py redo add REQ-1 merge"), Allow)
    assert isinstance(shell_rule("python3 aw/aw.py redo add REQ-1 publish"), Allow)
    assert isinstance(shell_rule('aw redo add REQ-1 "person"'), Allow)


@pytest.mark.parametrize("command", ["ls", "ls -la src", "cat a b", "head -n 5 f", "tail -n 5 f", "wc -l f", "grep -rn 'x|y' src", "stat f", "pwd"])
def test_a_command_that_only_reads_is_as_good_as_the_reading_tool(command: str) -> None:
    """D-225: 45 of 202 calls of a real session were denied, many of them these."""
    assert shell_rule(command) == Allow(), command
