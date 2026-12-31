"""What waits on the person, as one package with one code (spec SP10 §5.3).

`current` turns the step of the run loop into the package of this moment: the things to approve together,
or the things that need words of the person first, or only what the step says. The packages of one step
come one after another in a fixed order, so at most one waits at a time. It is worked out from the items
of the step, never from what else could wait: a step that asks for something else is no approval.

Nothing here knows an agent: `aw.person` acts on a package, an adapter shows it.
"""

from __future__ import annotations

import json
import re
import textwrap
from dataclasses import dataclass
from typing import Callable, Dict, List, Optional, Sequence, Tuple

from aw import approvals, comments, decisions, directives, exceptions, judge, loop, machine_runs, merging, moves, mutation, packages, properties, publish, review, reviewer, target, tasks
from aw.checks import Context, breakdown, implement, operate
from aw.checks import deploy as deploy_checks
from aw.checks.breakdown import TASKS_FILE
from aw.checks.design import DESIGN_FILE, is_high, options
from aw.checks.require import QUESTIONS_FILE, REQUIREMENTS_FILE, effective_risk
from aw.contract import load_contract
from aw.declaration import PATH as DECLARATION_FILE
from aw.formats import ARTIFACT_FILES
from aw.formats.directives import CANCEL
from aw.formats.read import HEAD, Doc, Item as Part, parse
from aw.formats.review import MERGE as SAYS_MERGE
from aw.git import GitError
from aw.pointers import shown
from aw.secrets import scan_secrets
from aw.store import WORK_ITEM_FILE, _parts
from aw.text import digest, set_digest

NO_RELEASE = "no: repo không khai lệnh phát hành"
RULE = "rule"  # the item of a rule that waits for the person's yes (`aw.proposed`): a package of its own
PUBLISH = "publish"  # an item that only says what approving does: no mark is written for it
MERGE = "merge"  # an item that is done, not marked: the merge, inside the command of the person (`aw.merging`)
_OF_MERGE = MERGE + ":"  # the items that only show what is merged
_BESIDE_WORDS = re.compile(r"DIR-[0-9]+:[a-z]+(?:-[0-9]+)?")  # the items that only show what words of the person come to
_WIDE, _MANY, _CRITERIA = 100, 24, 12  # a line, the lines of an item, the lines to check by hand
_LEAST = 8  # lines of a list shown however long what may not be cut is
_QUOTED = 3  # the paragraphs of a source shown
_LABEL, _COMMAND = 14, 30
_NONE = "none"


@dataclass(frozen=True)
class Item:
    """One thing of a package. `default`: what is written for it when the person approves without a word."""

    id: str
    label: str
    lines: Tuple[str, ...]
    digest: str
    default: str = ""
    also: str = ""  # a digest of what the lines show from a file `digest` does not cover, cuts and all


@dataclass(frozen=True)
class Package:
    """`items` are approved together under `code`, in this order; while `asks` need words there is nothing
    to approve. `note`: what the step says, when it is about neither."""

    work: str
    stage: str
    items: Tuple[Item, ...]
    asks: Tuple[Item, ...]
    files: Tuple[str, ...]
    check: Tuple[str, ...]
    change: str
    code: str
    first: bool
    needs_code: bool
    note: str
    skip: str = ""  # what to type to answer none of `asks`


def marked(item: Item) -> bool:
    """Whether approving the package writes a mark for `item`."""
    return item.id not in (PUBLISH, MERGE) and not item.id.startswith(_OF_MERGE) and _BESIDE_WORDS.fullmatch(item.id) is None


def code_of(items: Sequence[Item]) -> str:
    """Four characters that change when an item, its content, a line shown of it or what is written for it
    changes: a code typed names exactly what was on the screen."""
    said = json.dumps([[i.id, i.digest, i.default, i.also, list(i.lines)] for i in items], ensure_ascii=False)
    return digest(said).split(":", 1)[1][:4].upper()


# --- the step, as things to act on ------------------------------------------------------------------

_BARE = re.compile(r"(?:Q|ALERT|DEC|TSK|DIR)-[0-9]+|work-item|requirements|design|review-report")
_SAID = (
    (re.compile(r"aw (?:answer|confirm|task record) ((?:Q|TSK|EXC)-[0-9]+|dep:[a-z0-9-]+|rollback)"), None),
    (re.compile(r"aw set ((?:FIND|CMT|OPS)-[0-9]+) (?:Choice|Decision) .*"), None),
    (re.compile(r"aw set head Release .*"), "release"),
    (re.compile(r"aw set head Window .*"), "window"),
    (re.compile(r"aw approve touched"), "touched"),
    (re.compile(r"aw (read-sensitive|accept)"), None),
)


def _target(item: str) -> Optional[str]:
    """What a line of a `human` step is about; None when no command of the person settles it."""
    if _BARE.fullmatch(item):
        return item
    for pattern, name in _SAID:
        found = pattern.fullmatch(item)
        if found is not None:
            return name or found.group(1)
    return None


# --- words from the files ---------------------------------------------------------------------------


def _line(text: str, wide: int = _WIDE) -> str:
    """File text on one line: nothing hidden, cut in sight."""
    flat = " ".join(packages.shown_text(text).split())
    return flat if len(flat) <= wide else flat[: wide - 1].rstrip() + "…"


def _whole(text: str, wide: int = _WIDE) -> List[str]:
    """File text over as many lines as it takes, for what must be read to the end."""
    out: List[str] = []
    for line in packages.shown_text(text).split("\n"):
        words = line.split()
        flood = any(len(w) > 2 * wide for w in words)  # a path stays whole, so that it can be copied
        out += textwrap.wrap(" ".join(words), wide, break_long_words=flood, break_on_hyphens=False)
    return out


def _held(lines: Sequence[str], file: str, first: Sequence[str] = (), last: Sequence[str] = ()) -> Tuple[str, ...]:
    """`first`, then `lines`, then `last`: `_MANY` lines if `lines` can be cut that far, and how many more
    of them the file has. What is in `first` and `last` is never cut: the person approves it too."""
    room = max(_MANY - len(first) - len(last), _LEAST)
    if len(lines) > room:
        lines = [*lines[: room - 1], "… và %d dòng nữa trong %s" % (len(lines) - room + 1, file)]
    return (*first, *lines, *last)


def _numbers(doc: Optional[Doc], prefix: str) -> List[Part]:
    return [i for i in doc.items if i.id.startswith(prefix + "-")] if doc is not None else []


def _blank(value: Optional[str]) -> bool:
    return (value or "").strip() in ("", _NONE, "TODO")


def _changes(ctx: Context, artifact: str) -> Callable[[str], str]:
    """How a part differs from the last approval of `artifact`, as a mark after its title."""
    old = packages.previous_parts(ctx, artifact)
    now = _parts(ctx.work.texts(), artifact)

    def mark(key: str) -> str:
        if old is None or old.get(key) == now.get(key):
            return ""
        return " (đổi)" if key in old else " (mới)"

    return mark


def _gone(ctx: Context, artifact: str) -> List[str]:
    now = _parts(ctx.work.texts(), artifact)
    old = [k for k in packages.previous_parts(ctx, artifact) or {} if k not in now]
    return ["đã bỏ: %s" % _line(", ".join(old))] if old else []


def _by_hand(ctx: Context, stage: str) -> List[str]:
    """A judgement run by hand while the declaration has a command for it (D-096)."""
    found = packages.manual_judged(ctx, stage)
    return ["! lượt chấm %s làm bằng tay dù lời khai có lệnh chấm; tự đọc kỹ" % ", ".join(found)] if found else []


# --- the words of the person, and what came of them ----------------------------------------------------

NAMES = {"work-item": "phạm vi", "requirements": "yêu cầu", "design": "thiết kế", "task-plan": "kế hoạch task", "review-report": "báo cáo rà"}


KEPT_AS_IS = "same"  # the item of a package that says that nothing had to change


def named(refs: Sequence[str]) -> str:
    """What words touch, as the person calls it."""
    return ", ".join(NAMES.get(r, r) for r in refs)


def of_words(ctx: Context, ident: str) -> List[Item]:
    """What the person agrees to when they confirm `ident`: their words, what they were taken for, and what that
    undoes or ends. Only the first item gets a mark."""
    found, doc = directives.item(ctx, ident), ctx.parsed(directives.FILE).doc
    if found is None or doc is None:
        return [Item(ident, ident, ("không đọc được %s" % directives.FILE,), "")]
    refs, but = directives.on(found), found.fields.get("Objection", "")
    out = [Item(ident, "lời bạn", tuple(_whole("“%s”" % directives.words(found))), doc.parts[ident])]

    def add(name: str, label: str, *lines: str) -> None:
        out.append(Item("%s:%s" % (ident, name), label, tuple(said for line in lines for said in _whole(line)), ""))

    as_before = ", như trước khi bạn nói lại" if directives.still(found) else ""
    if directives.meaning(found) == CANCEL:
        if as_before:
            add("on", "tôi hiểu", "huỷ việc" + as_before)
        sends = ["engine đẩy dấu huỷ lên nhánh, để cổng của PR đóng"] if publish.follows(ctx) else []
        add("ends", "sẽ dừng", "mọi stage; thay đổi không được merge", *sends)
        add("stays", "còn giữ", "nhánh %s, hồ sơ, worktree" % publish.branch(ctx))
        if publish.out(ctx):
            url = publish.opened(ctx)
            theirs = ["đóng PR %s" % url if url is not None else "đóng pull request của nhánh này, nếu đã mở"]
            if not sends:
                theirs.append("đẩy dấu huỷ, chưa đẩy thì cổng của PR vẫn mở: ! git push origin %s" % publish.branch(ctx))
            add("yours", "bạn tự làm", *theirs)
    elif directives.unmoved(ctx, found):
        for one in directives.earlier(ctx, found):
            add("before-" + one.id[4:], "lời trước", "“%s” (%s)" % (directives.words(one), one.id))
        add("on", "tôi hiểu", "nói về %s%s" % (named(refs), as_before))
        changed = [a for a in directives.touched(found) if a not in directives.as_is(found)]
        if changed:
            add("done", "đã sửa", named(changed))
            add(KEPT_AS_IS, "giữ nguyên", "%s: agent thấy bản đang có đã đúng ý bạn" % named(directives.as_is(found)))
        else:
            add(KEPT_AS_IS, "kết quả", "không đổi chữ nào: agent thấy bản đang có đã đúng ý bạn")
    else:
        cost = directives.cost(ctx, refs)
        marks = ["%s lượt %s" % (NAMES[m], review.current(ctx) or "?") if m == review.ARTIFACT else NAMES.get(m, m) for m in cost.marks]
        add("on", "tôi hiểu", "đổi %s%s" % (named(refs), as_before))
        add("marks", "mất dấu", ", ".join(marks) or "không dấu nào")
        add("tasks", "làm lại", ", ".join(cost.tasks) or "không task nào")
        for one, both in directives.beside(ctx, found):
            add("beside-" + one.id[4:], "lời khác", "“%s” (%s) cũng đụng %s" % (directives.words(one), one.id, named(both)))
    if but:
        add("but", "agent nghĩ", but)
    return out


def _before(ctx: Context, commit: str, file: str) -> Optional[Doc]:
    """`file` of the work as it was at `commit`."""
    try:
        raw = ctx.git.show(commit, "%s/%s" % (ctx.work.rel, file))
        return None if raw is None else parse(ARTIFACT_FILES[file], raw.decode("utf-8"), file)[0]
    except (GitError, UnicodeDecodeError):
        return None


def _lines_of(doc: Doc, key: str) -> List[Tuple[str, str]]:
    """The lines of the part `key` without the marks of the file, each with what counts in it: that a need points at the
    words of the person (`DIR-1` in its `Sources`) changes nothing in it."""
    out = [re.sub(r"^(?:#+|-)\s+", "", line.strip()) for line in doc.text(key).split("\n")] if key in doc.parts else []
    plain = [line[len(key) :].lstrip(" —") if line.startswith(key) else line for line in out if line]
    return [(line, _undirected(line)) for line in plain]


def _undirected(line: str) -> str:
    name, colon, refs = line.partition(":")
    if name != "Sources" or not colon:
        return line
    return "Sources: " + ", ".join(r.strip() for r in refs.split(",") if not re.fullmatch(r"DIR-[0-9]+", r.strip()))


def _alike(old: Doc, now: Doc, key: str) -> bool:
    """The part says what it said."""
    if (key in old.parts) != (key in now.parts):
        return False
    return old.parts.get(key) == now.parts.get(key) or [c for _, c in _lines_of(old, key)] == [c for _, c in _lines_of(now, key)]


def _only(doc: Doc, key: str, other: Doc) -> List[str]:
    """The lines of the part `key` that `other` does not have in it."""
    there = [counts for _, counts in _lines_of(other, key)]
    where = "đầu file" if key == HEAD else key
    return [line for said, counts in _lines_of(doc, key) if counts not in there for line in _whole("%s: %s" % (where, said))]


def moved(ctx: Context, artifact: str) -> List[Item]:
    """What changed in `artifact` since the person said they wanted it changed, old beside new; nothing once they
    approved a version of it after that. It comes first in the package, and has no mark of its own."""
    asked = directives.unapproved(ctx, artifact)
    if not asked:
        return []
    first, file = asked[0], _FILES[artifact]
    old, now = _before(ctx, first.fields.get("From", _NONE), file), ctx.parsed(file).doc
    said = [line for d in asked for line in _whole("“%s” (%s)" % (directives.words(d), d.id))]
    if old is None or now is None:
        return [Item(first.id + ":said", "theo lời bạn", (*said, "không đọc được bản cũ"), "")]
    named_here = dict.fromkeys(o for d in asked for o in directives.on(d) if o != artifact and directives.artifact_of(o) == artifact)
    said += ["! %s bạn nói tới mà chưa đổi chữ nào" % o for o in named_here if _alike(old, now, o)]
    keys = [k for k in dict.fromkeys([*named_here, *now.parts, *old.parts]) if not _alike(old, now, k)]
    was = [line for k in keys for line in _only(old, k, now) or (["%s: (chưa có)" % k] if k not in old.parts else [])]
    become = [line for k in keys for line in _only(now, k, old) or (["%s: (đã bỏ)" % k] if k not in now.parts else [])]
    out = [Item(first.id + ":said", "theo lời bạn", tuple(said), "")]
    for name, label, lines in (("was", "trước", was), ("now", "sau", become)):
        if lines:
            out.append(Item("%s:%s" % (first.id, name), label, _held(lines, file), ""))
    return out


_FILES = {"work-item": WORK_ITEM_FILE, "requirements": REQUIREMENTS_FILE, "design": DESIGN_FILE}


# --- one item each ----------------------------------------------------------------------------------


def _start(ctx: Context, base: str) -> str:
    """The code the work starts from, which the person confirms with the scope (CAP-plan-03)."""
    if base == "none":
        return "điểm xuất phát: chưa có mã"
    if not re.fullmatch(r"[0-9a-f]{7,64}", base):  # the agent's text: never an argument of git
        return _line("điểm xuất phát: %s" % (base or "chưa ghi"))
    try:
        subject = ctx.git.run("log", "-1", "--format=%s", base, "--").strip()
    except GitError:
        subject = ""
    if not subject or scan_secrets(subject):
        return "điểm xuất phát: " + base[:7]
    return _line("điểm xuất phát: %s “%s”" % (base[:7], subject))


def _by_rule(ctx: Context, artifact: str) -> List[str]:
    """That a rule covers this artifact and still leaves it to the person, or approved it when it could not."""
    from aw import ruled

    return [line for said in ruled.about(ctx, artifact) for line in _whole("! " + said)]


def _work_item(ctx: Context) -> Item:
    doc = ctx.parsed(WORK_ITEM_FILE).doc
    lines: List[str] = []
    if doc is not None:
        lines.append("loại việc: %s; nhánh đích: %s" % (_line(doc.head.get("Job type", "?")), _line(doc.head.get("Target", "?"))))
        lines.append(_start(ctx, doc.head.get("Base", "")))
        for row in doc.tables.get("Sources", []):
            trust = "tin cậy" if row.get("Trust") == "trusted" else "không tin cậy"
            whose = "lời bạn" if row.get("Kind") == "person" else "%s %s" % (row.get("Kind"), row.get("Ref"))
            lines.append(_line("nguồn %s: %s (%s)" % (row.get("Source"), whose, trust)))
            source = ctx.parsed("sources/%s.md" % row.get("Source")).doc
            said = source.items if source is not None else []
            lines += ["  “%s”" % _line(p.body.replace("> ", ""), _WIDE - 4) for p in said[:_QUOTED]]
            if len(said) > _QUOTED:
                lines.append("  … và %d đoạn nữa trong sources/%s.md" % (len(said) - _QUOTED, _line(str(row.get("Source")))))
    return Item("work-item", "phạm vi", _held(lines, WORK_ITEM_FILE, first=_by_rule(ctx, "work-item") + _by_hand(ctx, "plan")), ctx.work.version("work-item") or "")


def _requirements(ctx: Context) -> Item:
    doc = ctx.parsed(REQUIREMENTS_FILE).doc
    mark = _changes(ctx, "requirements")
    held = properties.of(ctx)
    lines: List[str] = []
    for req in _numbers(doc, "REQ"):
        lines.append(_line("%s %s" % (req.id, req.title)) + mark(req.id))
        lines += _under(held[req.id], "  tính chất: ", "    ") if req.id in held else []
    lines += _gone(ctx, "requirements")
    first = _by_rule(ctx, "requirements") + [line for w in breakdown.skip_warnings(ctx) for line in _whole("! " + w)] + _by_hand(ctx, "require")
    doubts = judge.doubts(ctx, "require")
    for said in doubts:
        first += _under(said, "! agent chấm ngờ ", "  ")
    first += ["  (không chặn; muốn agent sửa thì từ chối và nói chỗ nào)"] if doubts else []
    last: List[str] = []
    if doc is not None:
        for row in doc.tables.get("Skipped stages", []):
            stage = row.get("Stage", "").strip().strip("`")
            first += _whole("bỏ %s: %s" % (stage, row.get("Reason", ""))) if stage else []
        out = len(doc.tables.get("Out of scope", []))
        last += ["ngoài phạm vi: %d đoạn của nguồn, lý do ở %s" % (out, REQUIREMENTS_FILE)] if out else []
        risk = {"normal": "thường", "high": "cao"}.get(effective_risk(doc) or "", "chưa rõ")
        last.append(_line("rủi ro: %s (%s)" % (risk, doc.head.get("Risk reason", ""))))
    questions = ctx.parsed(QUESTIONS_FILE).doc
    shown_of: Dict[str, str] = {}
    for q in _numbers(questions, "Q"):
        if questions is not None and _blank(q.fields.get("Answer")):
            last += _whole("%s %s" % (q.id, q.body))
            last += ["  " + line for line in _whole("tạm giả định: %s" % q.fields.get("Assumption", ""))]
            shown_of[q.id] = questions.parts[q.id]
    version = ctx.work.version("requirements") or ""
    return Item("requirements", "yêu cầu", _held(lines, REQUIREMENTS_FILE, first, last), version, also=set_digest(shown_of))


def _under(text: str, head: str, indent: str) -> List[str]:
    """`head`, then `text` to its end: its first line beside `head`, the rest under `indent`, without the
    bullets of the file. What a person decides on is never cut (spec SP10 §5.5)."""
    lines = [line.strip() for line in text.split("\n") if line.strip()] or [""]
    out: List[str] = []
    for n, line in enumerate(lines):
        lead = indent if n else head
        said = _whole(line[2:] if line.startswith("- ") else line, _WIDE - len(lead)) or [""]
        out += [(lead + said[0]).rstrip(), *(indent + more for more in said[1:])]
    return out


def _design(ctx: Context) -> Item:
    doc = ctx.parsed(DESIGN_FILE).doc
    mark = _changes(ctx, "design")
    decided: List[str] = []
    for dec in _numbers(doc, "DEC"):
        letter = dec.fields.get("Chosen", _NONE)
        decided.append(_line("%s %s" % (dec.id, dec.title)) + mark(dec.id))
        decided += _under(dec.subsections.get("Option " + letter, ""), "  chọn %s: " % letter, "    ")
        for other in options(dec):
            if other != letter:  # named by its first line, so that the person knows what was passed over
                named = dec.subsections.get("Option " + other, "").strip().split("\n")[0]
                decided += _under(named, "  không chọn %s: " % other, "    ")
    lines = [_line("%s %s" % (i.id, i.title)) + mark(i.id) for i in _numbers(doc, "DES")]
    lines += _gone(ctx, "design")
    first = [*_by_rule(ctx, "design"), *_by_hand(ctx, "design"), *decided]
    return Item("design", "thiết kế", _held(lines, DESIGN_FILE, first=first), ctx.work.version("design") or "")


def _question(ctx: Context, ident: str) -> Item:
    doc = ctx.parsed(QUESTIONS_FILE).doc
    item = doc.item(ident) if doc is not None else None
    if doc is None or item is None:
        return Item(ident, ident, ("không đọc được %s" % QUESTIONS_FILE,), "")
    said = _whole("tạm giả định: %s" % item.fields.get("Assumption", ""))
    said.append("đúng như giả định thì gõ: /aw %s giữ" % ident)
    return Item(ident, ident, (*_whole(item.body), *said), doc.parts[ident])


def _alert(ctx: Context, ident: str) -> Item:
    doc = ctx.parsed(REQUIREMENTS_FILE).doc
    item = doc.item(ident) if doc is not None else None
    if doc is None or item is None:
        return Item(ident, ident, ("không đọc được %s" % REQUIREMENTS_FILE,), "", "not-followed")
    lines = (
        *_whole("nguồn có câu giống lệnh cho agent (%s): %s" % (item.fields.get("Paragraph", ""), item.body)),
        *_whole("ghi khi duyệt: không yêu cầu nào làm theo câu này. Câu chính đáng thì gõ: /aw %s chính đáng" % ident),
    )
    return Item(ident, ident, lines, doc.parts[ident], "not-followed")


def _decision(ctx: Context, ident: str, ask: bool) -> Item:
    doc = ctx.parsed(DESIGN_FILE).doc
    item = doc.item(ident) if doc is not None else None
    if doc is None or item is None:
        return Item(ident, ident, ("không đọc được %s" % DESIGN_FILE,), "")
    lines = _under(item.subsections.get("Problem", ""), "%s: " % _line(item.title), "  ")
    if ask:
        for letter in options(item):
            lines += _under(item.subsections.get("Option " + letter, ""), "%s: " % letter, "  ")
    else:
        letter = item.fields.get("Chosen", _NONE)
        lines += _under(item.subsections.get("Option " + letter, ""), "bạn đã chọn %s: " % letter, "  ")
        lines += _under(item.subsections.get("Critique", ""), "phản biện: ", "  ")
    return Item(ident, ident, tuple(lines), decisions.kept_digest(doc, ident))


def _wide(ctx: Context, ident: str) -> Item:
    doc = ctx.parsed(TASKS_FILE).doc
    item = doc.item(ident) if doc is not None else None
    if item is None:
        return Item(ident, ident, ("không đọc được %s" % TASKS_FILE,), "")
    lines = (
        _line(item.title),
        "phần mã được sửa khớp %d file, ngưỡng là %d" % (breakdown.matched(ctx, item), breakdown.limit(ctx)),
        _line("lý do: %s" % item.fields.get("Over threshold reason", "")),
    )
    return Item(ident, ident, lines, breakdown.reason_digest(item))


def _manual(ctx: Context, ident: str) -> Item:
    item = next((i for i in tasks.items(ctx) if i.id == ident), None)
    said = _line("%s: %s" % (item.title, item.body)) if item is not None else ident
    return Item(ident, ident, ("agent đã làm xong, phần này máy không tự kiểm được", said), "")


_PLACE = re.compile(r"(?P<kind>secret|rule):(?:(?P<rule>[^:]+):)?(?P<file>[^:]+)#L(?P<line>[0-9]+)(?::.*)?")


def _blocked(item: str) -> str:
    """What an exception lets through, by its place: the name of a secret found is itself secret-looking."""
    found = _PLACE.fullmatch(item)
    if found is None:
        return shown(item)
    return "%s ở %s dòng %s" % (found["rule"] or found["kind"], shown(found["file"]), found["line"])


def _exception(ctx: Context, ident: str) -> Item:
    entry = next((e for e in exceptions.listed(ctx) if e["id"] == ident), None)
    if entry is None:
        return Item(ident, ident, ("không đọc được ngoại lệ này",), "")
    lines = [_line("cho qua: %s" % _blocked(entry["item"])), *_whole("lý do của agent: %s" % entry["reason"])]
    lines += [packages.shown_text(s)[:_WIDE] for s in exceptions._snippet(ctx, entry["item"])]
    return Item(ident, ident, tuple(lines), exceptions.sign(ctx.work.name, entry["item"], entry["key"], entry["reason"]))


def _dependency(ctx: Context, ident: str) -> Item:
    name = ident[len("dep:") :]
    version, reason = implement.deps_needing_people(ctx).get(name, ("", ""))
    lines = (_line("%s %s" % (name, version)), *_whole("lý do của agent: %s" % reason))
    return Item(ident, "phụ thuộc mới", lines, implement.dep_digest(ctx.work.name, name, version, reason))


def _touched(ctx: Context) -> Tuple[Item, Tuple[str, ...]]:
    """The parts of the declaration and the fence files the change touches and nobody marked, and their files."""
    open_ones = set(implement.unmarked(ctx))
    parts = {t: d for t, d, _ in implement.touched(ctx) if t in open_ones}
    lines: List[str] = []
    files: Dict[str, None] = {}
    for name in parts:
        kind, _, rest = name.partition(":")
        lines.append(_line("lời khai: %s" % rest if kind == "declaration" else "file rào: %s" % rest))
        files[DECLARATION_FILE if kind == "declaration" else rest] = None
    return Item("touched", "bị đụng", _held(lines, "thay đổi"), set_digest(parts)), tuple(files)


def _finds(ctx: Context, idents: Sequence[str]) -> List[Item]:
    """The findings nobody decided: approving the report as it is passes over them, said once, under the last."""
    report = review.doc(ctx, review.current(ctx) or 0)
    out: List[Item] = []
    for ident in idents:
        item = report.item(ident) if report is not None else None
        if report is None or item is None:
            out.append(Item(ident, ident, ("không đọc được báo cáo rà",), "", "skip"))
            continue
        where = item.fields.get("Location", "")
        lines = [_line(item.title if where in item.title else "%s (%s)" % (item.title, where))]
        if ident == idents[-1]:
            lines.append("duyệt gói là bỏ qua %d mục nên sửa này; muốn sửa thì gõ: /aw %s sửa" % (len(idents), ident))
        out.append(Item(ident, ident, tuple(lines), report.parts[ident], "skip"))
    return out


VERDICT = {"met": "đạt", "partial": "! đạt một phần", "not-met": "! KHÔNG đạt", "pending": "! chưa kết luận"}


def _machine(rows: Sequence[Dict[str, str]]) -> List[str]:
    """The runs of the machine: those that passed counted, the others told."""
    passed: Dict[str, int] = {}
    other: List[str] = []
    for row in rows:
        kind, result = row.get("Kind", ""), row.get("Result", "")
        if result == machine_runs.PASS:
            passed[kind] = passed.get(kind, 0) + 1
        else:
            other.append(_line("! máy chạy: %s %s: %s" % (kind, result, row.get("Detail", ""))))
    said = ", ".join("%s (%d lượt)" % pair for pair in passed.items())
    return ([_line("máy chạy đạt: %s" % said)] if said else []) + other


def _report(ctx: Context) -> Item:
    from aw import ruled

    number = review.current(ctx) or 0
    report = review.doc(ctx, number)
    first: List[str] = []  # the verdict, what warns and what blocks
    lines: List[str] = []
    if report is not None:
        merge = report.head.get("Merge verdict") == SAYS_MERGE
        first.append("phán quyết: merge được" if merge else "phán quyết: CHƯA merge; duyệt là để agent sửa các mục chặn dưới đây")
        verdicts = reviewer.verdicts(ctx, number)
        if verdicts is not None and verdicts.get("by") != "command":
            first.append("! lượt rà này làm bằng phiên mở tay; tự đọc kỹ")
        for find in review.finds(report):
            if find.fields.get("Level") == "block":
                first += _whole("! chặn: %s %s (%s)" % (find.id, find.title, find.fields.get("Location", "")))
        grouped: Dict[str, List[str]] = {}
        for row in report.tables.get("Verdicts", []):
            grouped.setdefault(row.get("Verdict", ""), []).append(row.get("Requirement", ""))
        lines += [_line("%s: %s" % (VERDICT.get(v, v), ", ".join(reqs))) for v, reqs in grouped.items()]
        by_rule = [r.target.rpartition(":")[2] for r in ruled.standing(ctx.records)]
        lines += [text for told in ruled.lines(ctx) for text in _whole(told)]
        for choice, said in (("skip", "bỏ qua"), ("fix", "sửa")):
            done = [f.id for f in review.finds(report) if f.fields.get("Level") != "block" and f.fields.get("Choice") == choice and f.id not in by_rule]
            lines += _whole("bạn đã chọn %s: %s" % (said, ", ".join(done))) if done else []
        lines += _machine(report.tables.get("Machine results", []))
        lines += [_line("đột biến: %s" % told) for told in mutation.lines(ctx)[:1]]
        lines += [text for told in moves.lines(ctx) for text in _whole(told)]
    return Item(review.ARTIFACT, "báo cáo rà", _held(lines, review.path(number), first=first), ctx.work.version(review.ARTIFACT) or "")


def _comment(ctx: Context, ident: str) -> Item:
    doc = comments.doc(ctx)
    item = doc.item(ident) if doc is not None else None
    if doc is None or item is None:
        return Item(ident, ident, ("không đọc được %s" % comments.COMMENTS_FILE,), "")
    said = _line("%s: %s" % (item.fields.get("Author", ""), item.body.replace("> ", "")))
    return Item(ident, ident, (said, "gõ: /aw %s sửa, hay trả lời, hay bỏ qua: <lý do>" % ident), doc.parts[ident])


def _signal(ctx: Context, ident: str) -> Item:
    doc = ctx.parsed(operate.FILE).doc
    item = doc.item(ident) if doc is not None else None
    if doc is None or item is None:
        return Item(ident, ident, ("không đọc được %s" % operate.FILE,), "")
    how = "gõ: /aw %s việc mới, hay bỏ: <lý do>; kèm được hoàn tác, hay không hoàn tác" % ident
    return Item(ident, ident, (_line(item.body), how), doc.parts[ident])


def _rollback(ctx: Context) -> Item:
    doc = deploy_checks.delivery(ctx)
    text = deploy_checks.rollback_text(doc) if doc is not None else ""
    lines = _whole(text)
    if doc is not None and deploy_checks.release_word(doc) == "yes":
        lines = _whole("có phát hành, ở: %s" % deploy_checks.environment(doc)) + lines
    elif doc is not None and deploy_checks.release_word(doc) == "no":
        lines = _whole("không phát hành: %s" % doc.head["Release"].partition(":")[2].strip()) + lines
    return Item("rollback", "đường lui", _held(lines, deploy_checks.DELIVERY_FILE), deploy_checks.rollback_digest(ctx) or "")


def merge_items(ctx: Context, plan: merging.Plan, alone: bool) -> List[Item]:
    """What a merge would do, all of it: the version reviewed, where it goes, and with `alone` whether it is released
    and the way back, which else are items of their own (`CAP-deploy-02`)."""
    number = review.approved(ctx) or 0
    entry = review.rounds(ctx).get(str(number), {})
    files = len(ctx.git.changed(plan.head, str(entry.get("commit"))))
    url = ctx.git.push_url()
    where = "%s ở %s" % (shown(plan.target), publish.place(url)) if url is not None else shown(plan.target)
    items = [
        Item(_OF_MERGE + "reviewed", "bản đã rà", ("báo cáo lượt %d, mã %s; %d file đổi" % (number, plan.version.split(":")[-1][:8], files),), plan.version),
        Item(MERGE, "merge vào", ("%s, đầu nhánh %s; chưa có gì mới từ lúc rà" % (where, plan.head[:7]),), merging.digest_of(plan)),
    ]
    doc = deploy_checks.delivery(ctx)
    if alone and doc is not None:
        if deploy_checks.release_word(doc) == "yes":
            out = "có, ở: %s; merge có thể tự kích hoạt phát hành" % deploy_checks.environment(doc)
        else:
            out = "không: %s" % doc.head.get("Release", "").partition(":")[2].strip()
        items.append(Item(_OF_MERGE + "release", "phát hành", tuple(_whole(out)), ""))
        lines = _held(_whole(deploy_checks.rollback_text(doc)), deploy_checks.DELIVERY_FILE)
        items.append(Item(_OF_MERGE + "rollback", "đường lui", lines, deploy_checks.rollback_digest(ctx) or ""))
    if plan.url is not None:
        items.append(Item(_OF_MERGE + "url", "PR", (plan.url, "engine không đọc CI của PR; xem ở link trước khi gõ"), ""))
    else:
        items.append(Item(_OF_MERGE + "ci", "CI", ("engine không biết CI có xanh không; xem trước khi gõ",), ""))
    return items


def _merge_with_these(ctx: Context) -> Optional[merging.Plan]:
    """The merge, when `Release` and the way back are all it waits for and no pull request is to be opened first."""
    plan = merging.planned(ctx) if publish.command(ctx) is None else None
    if plan is None:
        return None
    left = deploy_checks.holds(ctx)
    return plan if all(h.kind == "human" and all(_target(i) in ("release", "rollback") for i in h.items) for h in left) else None


def _merge(ctx: Context, stage: str) -> Optional[Package]:
    """The merge alone: everything else is met (spec SP10 §5.6)."""
    plan = merging.planned(ctx)
    if plan is None or deploy_checks.holds(ctx):
        return None
    files = [_own(ctx, review.path(review.approved(ctx) or 0)), _own(ctx, deploy_checks.DELIVERY_FILE)]
    check = ("! git diff --stat %s HEAD" % plan.head[:7],)
    return _build(ctx, stage, merge_items(ctx, plan, True), files=files, check=check, needs_code=True)


# --- how the person checks for themself --------------------------------------------------------------


def _last_commit(ctx: Context, files: Sequence[str]) -> Tuple[str, ...]:
    """The commit that last changed one of `files`, to look at."""
    try:
        found = ctx.git.history("HEAD", files) if ctx.git.head("HEAD") is not None else []
    except (GitError, OSError):  # a tree without git: the files are there to read all the same
        found = []
    return ("! git show %s" % found[-1][:7],) if found else ()


def _diff(ctx: Context, files: Sequence[str]) -> Tuple[str, ...]:
    paths = " ".join(shown(f) for f in files[:3])
    return ("! git diff %s HEAD -- %s" % (ctx.base[:7], paths),) if ctx.base and paths else ()


def _try_it(ctx: Context) -> Tuple[str, ...]:
    """The test command of the repo, then what each requirement promises."""
    out: List[str] = []
    declared = ctx.declaration.declaration.commands("implement") if ctx.declaration is not None else []
    ran = [re.sub(r" \*$", "", c.argv_text) for c in declared if c.kind == "test"]
    out += ["! %s" % c for c in ran[:1]]
    if len(ran) > 1:
        out.append("… và %d lệnh test nữa ở %s" % (len(ran) - 1, DECLARATION_FILE))
    wanted: List[str] = []
    for item in _numbers(ctx.parsed(REQUIREMENTS_FILE).doc, "REQ"):
        lines = item.subsections.get("Criteria", "").split("\n")
        wanted += [_line("%s: %s" % (item.id, line.strip()[2:])) for line in lines if line.strip().startswith("- ")]
    out += wanted[:_CRITERIA]
    if len(wanted) > _CRITERIA:
        out.append("… và %d dòng nữa trong %s" % (len(wanted) - _CRITERIA, REQUIREMENTS_FILE))
    return tuple(out)


def _merge_state(ctx: Context) -> Tuple[str, ...]:
    number = review.approved(ctx)
    entry = review.rounds(ctx).get(str(number)) if number is not None else None
    out = ["đã rà ở commit %s (%s)" % (str(entry.get("commit", ""))[:7], review.path(number or 0))] if isinstance(entry, dict) else []
    name = target.name(ctx)
    if name is not None and out:
        behind = target.behind(ctx, target.refresh(ctx, fetch=False))
        out.append("nhánh đích `%s` %s" % (shown(name), "đã có thêm commit" if behind else "chưa có commit mới từ lượt rà"))
    return tuple(out)


# --- the package ------------------------------------------------------------------------------------


def _build(
    ctx: Context, stage: str, items: Sequence[Item] = (), asks: Sequence[Item] = (), files: Sequence[str] = (),
    check: Sequence[str] = (), change: str = "", needs_code: bool = False, note: str = "", skip: str = "",
) -> Package:
    return Package(
        ctx.work.name, stage, tuple(items), tuple(asks), tuple(files), tuple(check), change,
        code_of(items) if items else "", all(r.kind == approvals.RULE for r in ctx.records), needs_code, note, skip,
    )


def _asked(ctx: Context, stage: str, wanted: Sequence[str]) -> Optional[Package]:
    """The things that need words of the person before anything can be approved."""
    asks: List[Item] = []
    change = ""
    files: List[str] = []

    def add(item: Item, file: str, how: str) -> None:
        nonlocal change
        asks.append(item)
        change = change or how
        if _own(ctx, file) not in files:
            files.append(_own(ctx, file))

    for name in wanted:
        if name.startswith("Q-"):
            add(_question(ctx, name), QUESTIONS_FILE, "/aw %s <trả lời>" % name)
        elif name.startswith("DEC-") and _unchosen(ctx, name):
            add(_decision(ctx, name, True), DESIGN_FILE, "/aw %s <chữ> vì <lý do>" % name)
        elif name.startswith("TSK-") and tasks.status(ctx, name) == tasks.WAITING:
            add(_manual(ctx, name), TASKS_FILE, "/aw %s <đã kiểm gì> | <thấy gì> | <vì sao không viết test>" % name)
        elif name.startswith("CMT-"):
            add(_comment(ctx, name), comments.COMMENTS_FILE, "/aw %s sửa" % name)
        elif name.startswith("OPS-"):
            add(_signal(ctx, name), operate.FILE, "/aw %s việc mới" % name)
        elif name == "window":
            how = ("theo dõi bản phát hành bao lâu? Ví dụ 7d là bảy ngày, 12h là mười hai giờ",)
            add(Item(name, "theo dõi", how, ""), operate.FILE, "/aw theo dõi 7d")
        elif name == "release" and _releases(ctx):
            how = ("có phát hành thay đổi này không? Không thì gõ: /aw phát hành không: <lý do>",)
            add(Item(name, "phát hành", how, ""), deploy_checks.DELIVERY_FILE, "/aw phát hành có")
    skip = "/aw cứ viết đi" if stage == "require" and loop.interviewed(ctx) else ""
    return _build(ctx, stage, asks=asks, files=files, change=change, skip=skip) if asks else None


def _own(ctx: Context, file: str) -> str:
    return "%s/%s" % (ctx.work.rel, file)


def _unchosen(ctx: Context, dec: str) -> bool:
    doc = ctx.parsed(DESIGN_FILE).doc
    return doc is not None and doc.item(dec) is not None and is_high(ctx) and not decisions.chosen(ctx, doc, dec)


def _releases(ctx: Context) -> bool:
    return ctx.declaration is not None and ctx.declaration.declaration.release_command() is not None


def _apart(ctx: Context, stage: str, wanted: Sequence[str]) -> Optional[Package]:
    """What the person approves on its own: what their words undo or end, exceptions, dependencies, fences, sensitive
    code (D-213)."""
    said = next((n for n in wanted if n.startswith("DIR-")), None)
    if said is not None:
        found = directives.item(ctx, said)
        ends = found is not None and directives.meaning(found) == CANCEL
        return _build(ctx, stage, of_words(ctx, said), files=[_own(ctx, directives.FILE)], change="/aw %s <nói lại>" % said, needs_code=ends)
    held = [n for n in wanted if n.startswith("EXC-")]
    if held:
        number = review.current(ctx)
        file = review.path(number) if stage == loop.STAGE_VERIFY and number is not None else "evidence/security.json"
        return _build(ctx, stage, [_exception(ctx, n) for n in held], files=[_own(ctx, file)])
    held = [n for n in wanted if n.startswith("dep:")]
    if held:
        return _build(ctx, stage, [_dependency(ctx, n) for n in held], files=[_own(ctx, implement.CHANGE_FILE)])
    if "touched" in wanted:
        item, files = _touched(ctx)
        return _build(ctx, stage, [item], files=files, check=_diff(ctx, files))
    if "read-sensitive" in wanted:
        files = tuple(review.sensitive_files(ctx))
        item = Item("read-sensitive", "mã nhạy cảm", _held(["bạn đã đọc phần đổi ở:"] + [_line(f) for f in files], "thay đổi"), review.sensitive_digest(ctx))
        return _build(ctx, stage, [item], files=files, check=_diff(ctx, files))
    return None


def _common(ctx: Context, stage: str, wanted: Sequence[str]) -> Optional[Package]:
    """What goes under one code: an artifact with what hangs on it."""
    if "release" in wanted or "rollback" in wanted:
        items = [_rollback(ctx)]
        if "release" in wanted:
            items.insert(0, Item("release", "phát hành", ("không phát hành: repo không khai lệnh phát hành",), "", NO_RELEASE))
        sending = publish.before(ctx)
        if sending:
            items.append(Item(PUBLISH, "đẩy, mở PR", tuple(sending), ""))
        plan = _merge_with_these(ctx)
        if plan is not None:
            items += merge_items(ctx, plan, False)
        return _build(ctx, stage, items, files=[_own(ctx, deploy_checks.DELIVERY_FILE)], check=_merge_state(ctx), needs_code=True)
    if review.ARTIFACT in wanted:
        finds = _finds(ctx, [n for n in wanted if n.startswith("FIND-")])
        items = list(finds)
        if "accept" in wanted:
            said = ("duyệt gói này là chấp nhận kết quả. Người yêu cầu là người khác thì gõ:", "/aw chấp nhận <tên>: <lời>")
            items.append(Item("accept", "chấp nhận", said, review.acceptance_digest(ctx)))
        items.append(_report(ctx))
        change = "/aw %s sửa" % finds[0].id if finds else ""
        return _build(ctx, stage, items, files=[_own(ctx, review.path(review.current(ctx) or 0))], check=_try_it(ctx), change=change)
    if "requirements" in wanted:
        items = moved(ctx, "requirements") + [_alert(ctx, n) for n in wanted if n.startswith("ALERT-")] + [_requirements(ctx)]
        first = next((i.id for i in _numbers(ctx.parsed(REQUIREMENTS_FILE).doc, "REQ")), None)
        files = [_own(ctx, REQUIREMENTS_FILE)] + ([_own(ctx, QUESTIONS_FILE)] if ctx.work.read(QUESTIONS_FILE) is not None else [])
        return _saved(ctx, stage, items, files, "/aw %s <điều muốn đổi>" % first if first else "")
    if "work-item" in wanted:
        return _saved(ctx, stage, [*moved(ctx, "work-item"), _work_item(ctx)], [_own(ctx, WORK_ITEM_FILE)], "")
    decs = [n for n in wanted if n.startswith("DEC-")]
    if decs and is_high(ctx):
        change = "/aw %s <chữ khác> vì <lý do>" % decs[0]
        return _saved(ctx, stage, [_decision(ctx, n, False) for n in decs], [_own(ctx, DESIGN_FILE)], change)
    if decs or "design" in wanted:
        first = next((i.id for i in _numbers(ctx.parsed(DESIGN_FILE).doc, "DEC")), None)
        return _saved(ctx, stage, [*moved(ctx, "design"), _design(ctx)], [_own(ctx, DESIGN_FILE)], "/aw %s <điều muốn đổi>" % first if first else "")
    wide = [n for n in wanted if n.startswith("TSK-") and stage == "breakdown"]
    if wide:
        return _saved(ctx, stage, [_wide(ctx, n) for n in wide], [_own(ctx, TASKS_FILE)], "/aw %s <điều muốn đổi>" % wide[0])
    return None


def _saved(ctx: Context, stage: str, items: Sequence[Item], files: Sequence[str], change: str) -> Package:
    return _build(ctx, stage, items, files=files, check=_last_commit(ctx, files), change=change)


def _names_a_command(ctx: Context, step: loop.Step) -> bool:
    """Whether the declaration names a command for what `step` asks of a session: the command gave no answer then."""
    if ctx.declaration is None or ctx.declaration.unapproved_parts:
        return False
    declared = ctx.declaration.declaration
    if step.stage == loop.STAGE_VERIFY:
        return declared.review is not None
    isolated = any(i.endswith("-" + judge.ISOLATED) for i in step.items)
    return (declared.judge_isolated if isolated else declared.judge) is not None


def _another_session(ctx: Context, step: loop.Step) -> str:
    """What the person does when an agent that did not write the artifacts has to judge or review them (D-225)."""
    what = "rà thay đổi" if step.stage == loop.STAGE_VERIFY else "chấm `%s`" % (step.items[0] if step.items else step.stage)
    return "\n".join(
        [
            "bước %s cần một phiên khác, không phải phiên đã viết phần này:" % what,
            "1. mở phiên Claude Code mới ở %s" % ctx.git.root,
            "2. trong phiên mới gõ /aw-judge, đợi nó báo đã lưu kết quả",
            "3. quay lại đây",
        ]
        + (
            [
                "Lệnh %s đã khai nhưng chưa cho kết quả. Nếu chỉ do mạng hay hạn mức và bạn chưa mở phiên đó: gõ /aw tiếp để chạy lại lệnh."
                % ("rà" if step.stage == loop.STAGE_VERIFY else "chấm"),
                "Đã mở phiên đó thì đừng gõ: kết quả của nó sẽ bị bỏ.",
            ]
            if _names_a_command(ctx, step)
            else []
        )
    )


def current(ctx: Context, step: loop.Step) -> Optional[Package]:
    """The package of `step`; None while nothing waits on the person."""
    if step.kind == "session":
        return _build(ctx, step.stage, note=_another_session(ctx, step), change="/aw tiếp")
    if step.kind not in ("human", "stuck"):
        return None
    said = [_line(line, 400) for line in step.text.split("\n") if line.strip()]
    if step.kind == "stuck":
        said += [_line("- " + i, 600) for i in step.items[:_CRITERIA]]  # the end of a finding says how to get out
        return _build(ctx, step.stage, note="\n".join(said))
    if (step.stage, list(step.items)) == (loop.STAGE_DEPLOY, [MERGE]):
        package = _merge(ctx, step.stage)
        if package is not None:
            return package
    wanted = [t for t in map(_target, step.items) if t is not None]
    for make in (_asked, _apart, _common):
        found = make(ctx, step.stage, wanted) if wanted else None
        if found is not None:
            return found
    return _build(ctx, step.stage, note="\n".join(said))


# --- the screen -------------------------------------------------------------------------------------

# a step speaks of the terminal; the person of a session has these
_HERE = (("nhắn “tiếp”", "gõ `/aw tiếp`"), ("chạy `aw continue`", "gõ `/aw tiếp`"), ("chạy `aw publish`", "gõ `/aw tiếp`"), ("In gói bằng `aw show`; ", ""), ("In gói cho người bằng `aw show`; ", ""))


def _command(typed: str, does: str) -> str:
    return "  " + (typed.ljust(_COMMAND) if len(typed) < _COMMAND else typed + "  ") + does


def rows(items: Sequence[Item]) -> List[str]:
    """The items to read: written last because the rest hangs on it, an artifact is read first; before it, what the
    words of the person changed in it."""
    out: List[str] = []
    lead = [i for i in items if i.id.startswith("DIR-")] + [i for i in items if i.id in (review.ARTIFACT, "requirements")]
    for item in lead + [i for i in items if i not in lead]:
        for n, line in enumerate(item.lines):
            out.append(("  " + (item.label if n == 0 else "").ljust(_LABEL) + line).rstrip())
    return out


def _block(title: str, lines: Sequence[str]) -> List[str]:
    return [title] + ["  " + line for line in lines] + [""] if lines else []


def place(stage: str) -> str:
    """`design (3/8)`: where a work is among the stages."""
    stages = load_contract().stage_ids()
    return "%s (%d/%d)" % (stage, stages.index(stage) + 1, len(stages)) if stage in stages else stage


NEW_RULE = "luật mới, chưa có hiệu lực"


def _proposal(package: Package) -> str:
    out = ["aw · %s   %s" % (package.work, NEW_RULE), *("  " + line for line in package.items[0].lines), "", "GÕ TIẾP"]
    typed = (("/aw-approve", "đúng ý, cho hiệu lực"), ("/aw-rule <nói lại>", "chưa đúng"), ("/aw-reject", "bỏ, không đặt luật"))
    return "\n".join([*out, *(_command(*row) for row in typed), "", "Mã %s" % package.code])


def _own_words(package: Package) -> Optional[Tuple[str, List[Tuple[str, str]]]]:
    """(the title, what to type) of a package about words the person said themselves; None for any other."""
    if not package.items or not re.fullmatch(r"DIR-[0-9]+", package.items[0].id):
        return None
    again = (package.change, "tôi hiểu chưa đúng ý bạn")
    if package.needs_code:
        yes, no = ("/aw-approve %s" % package.code, "huỷ việc này"), ("/aw-reject <lý do>", "không huỷ")
        return "huỷ việc này", [yes, no, again]
    if any(i.id.endswith(":" + KEPT_AS_IS) for i in package.items):
        ident = package.items[0].id
        return "giữ nguyên như đang có", [("/aw-approve", "đúng, giữ nguyên"), ("/aw %s <phải đổi gì>" % ident, "chưa đúng, agent phải sửa")]
    yes, no = ("/aw-approve", "đồng ý, làm lại những thứ trên"), ("/aw-reject <lý do>", "thôi, giữ như cũ")
    return "đổi ý này làm lại việc đã xong", [yes, again, no]


def render(package: Package) -> str:
    """The package as the person sees it, and as the agent must print it: word for word."""
    if [i.id for i in package.items] == [RULE]:
        return _proposal(package)
    out = ["aw · %s   stage: %s" % (package.work, place(package.stage)), ""]
    of_theirs = _own_words(package)
    if of_theirs is not None:
        out += ["CHỜ BẠN DUYỆT · " + of_theirs[0]] + rows(package.items) + [""]
    elif package.items:
        merges = any(i.id == MERGE for i in package.items)
        out += ["CHỜ BẠN DUYỆT · " + ("duyệt là merge ngay, dưới tên bạn" if merges else "một mã duyệt cả gói")] + rows(package.items) + [""]
    elif package.asks:
        out += ["CẦN LỜI CỦA BẠN"] + rows(package.asks) + [""]
    else:
        note = package.note
        for old, new in _HERE:
            note = note.replace(old, new)
        out += _block("CẦN BẠN LÀM", note.split("\n"))
    out += _block("ĐỌC Ở ĐÂU", package.files) + _block("TỰ KIỂM", package.check)
    out.append("GÕ TIẾP")
    if of_theirs is not None:
        out += [_command(*row) for row in of_theirs[1]] + ["", "Mã %s" % package.code]
    elif package.items:
        does = "merge ngay" if package.items[0].id.startswith(_OF_MERGE) else "duyệt cả gói này, rồi merge ngay" if merges else "duyệt cả gói này"
        out.append(_command("/aw-approve %s" % package.code if package.needs_code else "/aw-approve", does))
        if package.change:
            out.append(_command(package.change, "đổi một mục"))
        if package.items[0].id.startswith(_OF_MERGE):
            out.append(_command("/aw tiếp", "khi bạn đã tự merge"))
            out.append(_command("/aw-reject review-report: <lý do>", "chưa đúng, làm lại"))
        else:
            out.append(_command("/aw-reject <lý do>", "chưa đúng, làm lại"))
        out.append("")
        if package.first:
            out.append("Mã %s là dấu vân của đúng nội dung trên. Nội dung đổi thì mã đổi," % package.code)
            out.append("nên bạn không thể duyệt nhầm bản cũ.")
        else:
            out.append("Mã %s" % package.code)
    elif package.asks:
        out.append(_command(package.change, "trả lời một mục"))
        out += [_command(package.skip, "thôi hỏi, dùng các giả định trên")] if package.skip else []
    else:
        out.append(_command(package.change or "/aw tiếp", "khi bạn làm xong"))
    return "\n".join(out)
