"""A rule on its way from the words of the person to force (spec SP10 §5.5).

`/aw-rule <words>` keeps the words. The agent writes them as one line of the forms (`aw rule propose`), or the engine
does when they are such a line already. The engine shows what the line means and what it would do in this work, and
only the `/aw-approve` of the person sets it. With no words kept, the agent has nothing to propose."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Dict, List, Mapping, Optional, Tuple

from aw import approvals, commands, loop, ruled, rules
from aw.checks import Context
from aw.console import Refused
from aw.pending import RULE, Item, Package, code_of
from aw.pending import _whole as whole
from aw.secrets import scan_secrets
from aw.state import write_atomic
from aw.store import WorkDir
from aw.text import digest

_KEPT = ".aw/rule/%s.json"  # beside `.aw/person`: ignored by git, and `aw guard` lets the agent write only its drafts
_LONGEST = 1000  # characters of the words
_LABEL = 10
_WIDE = 88
_REACH = {
    rules.CONSTRAINT: "mọi việc của repo này, tới khi bạn thu hồi",
    rules.DECIDE: "mọi việc của repo này, tới khi bạn thu hồi",
    rules.DELEGATE: "chỉ việc này; hết khi việc xong",
}
_AWAY = {
    rules.FINDING: "phát hiện mức chặn; mức rủi ro; merge; phát hành",
    rules.DURABLE: "dấu bạn đã đặt hay đã bỏ; merge; phát hành",
    rules.DELEGATE: "câu hỏi chặn; phụ thuộc mới; báo cáo rà; merge; phát hành",
    rules.CONSTRAINT: "luật này không cho agent quyết thay bạn điều gì",
}
_RISK = "việc này rủi ro thường. Agent thấy khác thì uỷ quyền dừng và hỏi bạn"


@dataclass(frozen=True)
class Kept:
    """`line`: what the words mean, as the engine writes it; None until the agent proposed one."""

    words: str
    line: Optional[str]


def kept(work: WorkDir) -> Optional[Kept]:
    """What the person said and is not set yet; None when nothing readable says so."""
    try:
        data = json.loads((work.git.root / (_KEPT % work.name)).read_text(encoding="utf-8"))
        words, line = data["words"], data["line"]
        if data["format"] != 1 or not isinstance(words, str) or not isinstance(line, (str, type(None))):
            return None
        return Kept(words, None if line is None else rules.parse(line)[1])
    except (OSError, ValueError, KeyError, TypeError, Refused):
        return None


def _write(work: WorkDir, found: Kept) -> None:
    data = {"format": 1, "words": found.words, "line": found.line}
    write_atomic(work.git.root / (_KEPT % work.name), json.dumps(data, ensure_ascii=False) + "\n")


def forget(work: WorkDir) -> None:
    try:
        (work.git.root / (_KEPT % work.name)).unlink()
    except OSError:
        pass


def _check(work: WorkDir, line: str) -> str:
    """`line` as the engine writes it, when it may be set now."""
    said = rules.check(work.git, line, work.name)
    if said.kind == rules.DELEGATE and loop.is_merged(commands.build(work)):
        raise Refused("việc này đã merge, không còn gì để uỷ quyền")
    return said.line


def keep(work: WorkDir, words: str) -> bool:
    """Keep the words of the person in place of older ones; True when they are a line of the forms: it is proposed."""
    if len(words) > _LONGEST:
        raise Refused("luật dài quá %d ký tự; nói ngắn hơn, mỗi luật một ý" % _LONGEST)
    if scan_secrets(words):
        raise Refused("lời giống một secret nên không ghi (không in lại)")
    line = _check(work, words) if rules.is_form(words) else None
    _write(work, Kept(words, line))
    return line is not None


def propose(work: WorkDir, line: str) -> Package:
    """The agent says what the words of the person mean, as one line of the forms."""
    found = kept(work)
    if found is None:
        raise Refused("không có lời nào của người đang chờ thành luật: chỉ người bắt đầu một luật, bằng `/aw-rule <lời>`")
    _write(work, Kept(found.words, _check(work, line)))
    package = waiting(work)
    assert package is not None
    return package


# --- what the person is shown ------------------------------------------------------------------------------


def _rows(ctx: Context, found: Kept, line: str) -> List[Tuple[str, str]]:
    meant = rules.meaning(line)
    about = meant.what[0] if meant.kind == rules.DECIDE else meant.kind
    rows = [
        ("Lời bạn", "“%s”" % found.words),
        ("Tôi hiểu", line.replace(": ", " · ", 1)),
        ("Áp cho", _REACH[meant.kind]),
        ("Không đụng", _AWAY[about]),
    ]
    if rules.NEEDS in meant.what or rules.DESIGN in meant.what:
        rows.append(("Bạn chốt", _RISK))
    return rows + [("Thử", said) for said in ruled.trial(ctx, line)]


def waiting(work: WorkDir) -> Optional[Package]:
    """The rule proposed, as a package of one item; None when there is none."""
    found = kept(work)
    if found is None or found.line is None:
        return None
    lines: List[str] = []
    for label, said in _rows(commands.build(work), found, found.line):
        first, *more = whole(said, _WIDE) or [""]
        lines.append("%s: %s" % (label.ljust(_LABEL), first))
        lines += [" " * (_LABEL + 2) + rest for rest in more]
    item = Item(RULE, "luật mới", tuple(lines), digest("%s\n%s" % (found.line, found.words)))
    return Package(work.name, "", (item,), (), (), (), "", code_of([item]), False, False, "")


def approve(work: WorkDir, mark: Mapping[str, str]) -> str:
    """The person agreed to the line proposed: set the rule, with their own words and how they said yes."""
    found = kept(work)
    if found is None or found.line is None:
        raise Refused("không có luật nào đang chờ bạn duyệt")
    by: Dict[str, str] = {**mark, **approvals.identity(work.git)}
    rule, why = rules.add(work.git, found.line, found.words, work.name, by)
    forget(work)
    return rules.set_as(rule, why)
