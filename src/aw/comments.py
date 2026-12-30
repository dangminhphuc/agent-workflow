"""`aw comment` and what is decided about each comment (spec SP4c2 §5.5).

The person pastes one comment of a PR review. The engine writes it as `CMT-n` with the verbatim text, after
the secret scan; the agent fills in who, where and what kind; only the person decides (`fix`, `reply`, `skip`).
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import List, Optional

from aw import approvals, review
from aw.checks import Context
from aw.console import Console, Refused, require_human
from aw.formats import COMMENTS
from aw.formats.comments import CODE, FIX, NONE, REPLY, REQUIREMENT, UNKNOWN
from aw.formats.read import Doc, Item, parse
from aw.secrets import scan_secrets
from aw.store import WorkDir, save_files
from aw.text import normalise_str

COMMENT_LIMIT = 20000  # characters of one comment, after cleaning
IMPORT_LIMIT = 1_000_000  # bytes of a file given to `aw import`
COMMENTS_FILE = "comments.md"
PREFIX = "CMT"
_CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f​-‏‪-‮⁦-⁩﻿]")


def clean(raw: str) -> str:
    """What is saved of pasted text: LF line ends, no BOM, no control or hidden characters, no blank edges."""
    text = _CONTROL.sub("", raw.replace("\r\n", "\n").replace("\r", "\n"))
    return normalise_str(text).strip("\n").strip()


def _quote(text: str) -> str:
    return "\n".join(("> " + line).rstrip() for line in text.split("\n"))


def doc(ctx: Context) -> Optional[Doc]:
    parsed = ctx.parsed(COMMENTS_FILE)
    return parsed.doc if parsed.error is None else None


def items(ctx: Context) -> List[Item]:
    found = doc(ctx)
    return [i for i in found.items if i.id.startswith(PREFIX + "-")] if found is not None else []


def add(console: Console, work: WorkDir, path: Optional[Path], read: Optional[str] = None) -> str:
    """`aw comment [<file>]`: one comment becomes the next `CMT-n`. `read`: the text, when a test gives it."""
    require_human(console)
    from aw import commands

    if read is not None:
        raw = read
    elif path is not None:
        try:
            data = path.read_bytes()
        except OSError as e:
            raise Refused("không đọc được %s: %s" % (path, e)) from None
        if len(data) > 4 * COMMENT_LIMIT:
            raise Refused("file dài quá; một góp ý tối đa %d ký tự" % COMMENT_LIMIT)
        try:
            raw = data.decode("utf-8")
        except UnicodeError:
            raise Refused("file không phải UTF-8; chưa ghi gì") from None
    else:
        raw = console.read_all("Dán một góp ý, rồi Ctrl-D (Windows: Ctrl-Z, Enter):\n")
    text = clean(raw)
    if not text:
        raise Refused("góp ý rỗng; chưa ghi gì")
    if len(text) > COMMENT_LIMIT:
        raise Refused("góp ý dài quá %d ký tự; chưa ghi gì" % COMMENT_LIMIT)
    hits = scan_secrets(text)
    if hits:  # never quoted back
        where = ", ".join("%s (dòng %d)" % (h.kind, h.line) for h in hits[:5])
        raise Refused("góp ý giống một secret nên không ghi: %s; bỏ đoạn đó rồi chạy lại" % where)
    ctx = commands.build(work)
    if "approvals" in ctx.problems:
        raise Refused(ctx.problems["approvals"])
    saved_text = work.read(COMMENTS_FILE)
    number = max([ctx.state.ids.get(PREFIX, 0)] + [int(i.id.split("-")[1]) for i in items(ctx)]) + 1
    header = "# Comments\n\n" if saved_text is None else saved_text.rstrip("\n") + "\n\n"
    block = (
        "## CMT-%d\n- Author: %s\n- Link: %s\n- Location: %s\n- Proposed: %s\n- Decision: %s\n\n%s\n"
        % (number, UNKNOWN, UNKNOWN, UNKNOWN, UNKNOWN, NONE, _quote(text))
    )
    new_text = normalise_str(header + block)
    parsed, problems = parse(COMMENTS, new_text, COMMENTS_FILE)
    if problems:
        raise Refused("không dựng được `%s`: %s" % (COMMENTS_FILE, "; ".join(str(p) for p in problems)))
    human = approvals.human_values(ctx.records, parsed)
    result = save_files(work, {COMMENTS_FILE: new_text}, "aw: góp ý CMT-%d" % number, human, engine=True)
    if not result.ok:
        raise Refused("không ghi được: %s" % "; ".join(result.messages()))
    return "đã ghi `CMT-%d`; agent điền `Author`, `Link`, `Location`, `Proposed` (`aw save comments.md`), rồi bạn quyết: `aw set CMT-%d Decision fix|reply|\"skip: <lý do>\"`" % (number, number)


def _is(item: Item, field: str, value: str) -> bool:
    return item.fields.get(field, "").split(":", 1)[0].strip() == value


def unclassified(ctx: Context) -> List[str]:
    """Comments the agent has not classified yet (`Proposed: unknown`)."""
    return [i.id for i in items(ctx) if i.fields.get("Proposed") == UNKNOWN]


def undecided(ctx: Context) -> List[str]:
    """Comments the person has not decided (`Decision: none`)."""
    return [i.id for i in items(ctx) if i.fields.get("Decision", NONE) == NONE]


def unreplied(ctx: Context) -> List[str]:
    """Comments to reply to, with no reply written."""
    return [i.id for i in items(ctx) if _is(i, "Decision", REPLY) and not i.fields.get("Reply", "").strip()]


def _in_report(ctx: Context, cmt: str) -> bool:
    """Whether an approved report names the comment in a finding. Any round will do: from there the finding goes its own
    way, and the round that says it is fixed lists it no more."""
    named = re.compile(r"\b%s\b" % re.escape(cmt))
    reports = [review.doc(ctx, n) for n in review.approved_rounds(ctx)]
    return any(named.search(" ".join([f.title, f.body, *f.fields.values()])) for r in reports if r is not None for f in review.finds(r))


def open_fixes(ctx: Context) -> List[str]:
    """Comments decided `fix` whose way is not done: a reopening still asked, or (`code`) no finding that names it."""
    pending = {r.because for r in ctx.state.reopen}
    out = []
    for item in items(ctx):
        if not _is(item, "Decision", FIX):
            continue
        if item.id in pending or (item.fields.get("Proposed") == CODE and not _in_report(ctx, item.id)):
            out.append(item.id)
    return out


def blocking(ctx: Context) -> List[str]:
    """Why the gate of `deploy` is closed on account of comments; empty when none is."""
    out = ["góp ý `%s` chưa được agent phân loại (`Proposed`)" % c for c in unclassified(ctx)]
    out += ["góp ý `%s` chưa được người quyết: `aw set %s Decision fix|reply|\"skip: <lý do>\"`" % (c, c) for c in undecided(ctx)]
    out += ["góp ý `%s` quyết `reply` mà chưa có `Reply`" % c for c in unreplied(ctx)]
    out += ["góp ý `%s` quyết `fix` mà chưa xong (mở lại `verify`/`plan` rồi người duyệt)" % c for c in open_fixes(ctx)]
    return out


def on_decision(work: WorkDir, owner: str, value: str) -> None:
    """After the person wrote `Decision` of `owner`: `fix` reopens the stage the comment belongs to."""
    if value.split(":", 1)[0].strip() != FIX:
        return
    from aw import commands, loop

    ctx = commands.build(work)
    item = next((i for i in items(ctx) if i.id == owner), None)
    if item is None:
        return
    kind = item.fields.get("Proposed", UNKNOWN)
    stage = "verify" if kind == CODE else "plan" if kind == REQUIREMENT else None
    if stage is None:
        return
    said = " ".join(item.body.replace("> ", "", 1).split())[:300]
    where = item.fields.get("Location", UNKNOWN)
    how = (
        "ghi thành một `FIND-n` ở báo cáo rà, nêu `%s` ở tiêu đề" % owner
        if stage == "verify"
        else "thêm lời của người duyệt thành một nguồn (`aw source add <tên việc>`) rồi sửa yêu cầu"
    )
    reason = "góp ý PR %s (%s, %s): %s — %s" % (owner, kind, where, said, how)
    if any(r.stage == stage and r.because == owner for r in ctx.state.reopen):
        return
    loop.add_reopen(ctx, stage, owner, reason, "machine")
