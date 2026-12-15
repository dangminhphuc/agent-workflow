"""Spec SP5a §5.5: `aw show` prints what a person's command will ask."""

from __future__ import annotations

import argparse
from pathlib import Path

from typing import Set

from aw import cli, prompts
from aw.prompts import PROMPTS, annotate

SRC = Path(cli.__file__).parent


def _person_commands() -> Set[str]:
    """Names of the commands whose help says they are the person's alone, as the person types them."""
    names: Set[str] = set()
    parser = cli._parser()

    def walk(p: argparse.ArgumentParser, prefix: str) -> None:
        for action in p._actions:
            if not isinstance(action, argparse._SubParsersAction):
                continue
            helps = {c.dest: c.help for c in action._choices_actions}
            for name, sub in action.choices.items():
                full = (prefix + " " + name).strip()
                if "(chỉ người)" in (helps.get(name) or ""):
                    names.add(full)
                walk(sub, full)

    walk(parser, "")
    return names


def test_every_person_command_has_prompts() -> None:
    wanted = _person_commands()
    assert {"approve", "answer", "accept", "source add", "task record"} <= wanted
    assert wanted - set(PROMPTS) == set()


def test_prompts_match_the_code() -> None:
    code = "\n".join(p.read_text(encoding="utf-8") for p in SRC.rglob("*.py") if p.name != "prompts.py")
    for name, asked in PROMPTS.items():
        for text in asked:
            if text in (prompts.LINES, prompts.YES):
                continue
            literal = text.split("<")[0].rstrip()  # a `<chữ>` or `<stage>` stands for a value the code fills in
            assert literal in code, (name, text)


def test_annotate_adds_lines() -> None:
    out = annotate("lệnh: `aw answer Q-1`\n")
    assert "hỏi" in out and "1. Câu trả lời của bạn" in out


def test_annotate_leaves_other_lines() -> None:
    text = "lệnh: `aw next`\nchữ khác `aw save x`\n"
    assert annotate(text) == text


def test_annotate_approve_design_says_per_decision() -> None:
    """D-163 finding 5: `aw approve design` asks once per unkept DEC and once for the design."""
    out = annotate("lệnh: `aw approve design` (sau cùng)\n")
    assert "từng DEC-" in out and "cho thiết kế" in out
    assert "hỏi (`aw approve design`)" in out


def test_annotate_source_add_says_the_dot_line_and_no_yes() -> None:
    """D-172 finding 4: `aw source add` ends on a line holding only `.`, with no confirm at all."""
    out = annotate("lệnh: `aw source add 2026-12-15-x`\n")
    assert "kết thúc bằng một dòng chỉ có" in out
    assert "Gõ yes để ghi dấu" not in out


def test_annotate_task_record_names_the_three_parts() -> None:
    """D-172 finding 4: `aw task record` asks the three manual-check parts, no confirm."""
    out = annotate("lệnh: `aw task record TSK-1`\n")
    assert "Bạn đã kiểm gì" in out and "Bạn thấy gì" in out and "Vì sao không viết được test" in out
    assert "Gõ yes để ghi dấu" not in out


def test_annotate_comment_has_no_confirm() -> None:
    """D-172 finding 4: `aw comment` reads until Ctrl-D; no confirm follows."""
    out = annotate("lệnh: `aw comment`\n")
    assert "Ctrl-D" in out
    assert "Gõ yes để ghi dấu" not in out
