"""What the person of an agent session does, through the functions of the terminal commands
(spec SP10 §5.2).

There is one way to leave a mark: those functions. `Reply` is the console that answers what they ask
with the words the person typed in the session, so nothing here builds a record.
"""

from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Dict, List, Mapping, Optional, Sequence, Tuple

from aw import approvals, commands, guard, loop, sync, taskcmd, tasks
from aw.checks import implement
from aw.checks.design import DESIGN_FILE, is_high
from aw.checks.require import QUESTIONS_FILE, REQUIREMENTS_FILE
from aw.console import Refused
from aw.formats.read import HEAD
from aw.pending import Item, Package, current, render
from aw.secrets import scan_secrets
from aw.state import write_atomic
from aw.store import WorkDir
from aw.work import Busy, exclusive

VIA = "claude"  # the channel a mark says it came through
_ARTIFACTS = ("work-item", "requirements", "design", "review-report", "touched")
# the items written into a field of the person, with the value the package shows
_FIELDS = (("ALERT-", "Resolution"), ("FIND-", "Choice"))


class Reply:
    """A console whose person has already spoken: `yes` to the mark, `answers` to the other questions,
    each once and in order. A question that was not foreseen is refused, so that nothing is made up."""

    def __init__(self, answers: Sequence[Tuple[str, str]] = (), mark: Optional[Mapping[str, str]] = None) -> None:
        self.said: List[str] = []
        self.mark = dict(mark or {})
        self._answers = list(answers)

    def interactive(self) -> bool:
        return True

    def write(self, text: str) -> None:
        self.said.append(text)

    def ask(self, prompt: str) -> str:
        if prompt == approvals.PROMPT:
            return "yes"
        if self._answers and prompt.startswith(self._answers[0][0]):
            return self._answers.pop(0)[1]
        raise Refused("engine gặp lời hỏi ngoài dự kiến, chưa ghi gì: %s" % prompt)

    def read_all(self, prompt: str) -> str:
        raise Refused("engine gặp lời hỏi ngoài dự kiến, chưa ghi gì: %s" % prompt)


def _named(idents: Sequence[str]) -> str:
    return ", ".join("`%s`" % i for i in idents) or "không có"


def _approve_one(work: WorkDir, item: Item, mark: Mapping[str, str], typed: str) -> None:
    ident = item.id
    field = next((name for prefix, name in _FIELDS if ident.startswith(prefix)), None)
    if ident == "touched":
        parts = len(implement.unmarked(commands.build(work)))  # one question for each part
        commands.approve(Reply([("Duyệt riêng", "yes")] * parts, mark), work, ident)
    elif ident in _ARTIFACTS:
        commands.approve(Reply(mark=mark), work, ident)
    elif field is not None:
        commands.set_field(Reply(mark=mark), work, ident, field, item.default)
    elif ident == "release":
        commands.set_field(Reply(mark=mark), work, "head", "Release", item.default)
    elif ident == "accept":
        name = approvals.identity(work.git)["name"]
        commands.accept(Reply([("Tên người yêu cầu", name), ("> ", typed), ("> ", "")], mark), work)
    elif ident == "read-sensitive":
        name = approvals.identity(work.git)["name"]
        commands.read_sensitive(Reply([("Tên người đã đọc", name)], mark), work)
    else:
        commands.confirm(Reply(mark=mark), work, ident)


def approve(work: WorkDir, package: Package, typed: str) -> str:
    """Record the person's approval of every item of `package`, in its order. `typed`: what they typed,
    word for word; it is kept with each mark. A refusal half way says what was written and what was not."""
    if not package.items:
        raise Refused("không có gì để duyệt")
    sync.refuse_while_merging(work)
    typed = commands._typed(typed, "lệnh")
    mark = {"via": VIA, "code": package.code, "words": typed}
    for n, item in enumerate(package.items):
        try:
            _approve_one(work, item, mark, typed)
        except Refused as e:
            idents = [i.id for i in package.items]
            raise Refused("%s\nđã ghi: %s; chưa ghi: %s" % (e, _named(idents[:n]), _named(idents[n:]))) from None
    return "đã duyệt gói %s" % package.code


# --- sending a package back ---------------------------------------------------------------------------


def _newest_approved(work: WorkDir) -> str:
    """The artifact the person approved last and that still stands as they approved it."""
    records = commands.build(work).records
    for found in reversed(approvals.by_time(records)):
        if found.kind != "approve" or found.target not in commands.REJECTABLE:
            continue
        if approvals.in_force(records, found.target, ("approve", "reject")) is found and work.version(found.target) == found.digest:
            return found.target
    raise Refused("không có gì để từ chối: bạn chưa duyệt gì đang còn hiệu lực")


def _sent_back(idents: List[str]) -> List[str]:
    """What rejecting a package is about: the artifact it is for, or each exception or dependency in it."""
    if "review-report" in idents or "read-sensitive" in idents:
        return ["review-report"]
    for name in ("requirements", "design", "work-item"):
        if name in idents:
            return [name]
    if all(i.startswith(("EXC-", "dep:")) for i in idents):
        return idents
    for prefix, name in (("DEC-", "design"), ("TSK-", "task-plan")):
        if all(i.startswith(prefix) for i in idents):
            return [name]
    raise Refused("không biết gói này trả về đâu; nói với agent điều bạn muốn đổi")


def reject(work: WorkDir, package: Optional[Package], reason: str, typed: str) -> str:
    """`/aw-reject <reason>`: send back what waits, or, when nothing waits, what was approved last."""
    sync.refuse_while_merging(work)
    mark = {"via": VIA, "words": commands._typed(unicodedata.normalize("NFC", typed or reason), "lệnh")}
    reason = unicodedata.normalize("NFC", reason)
    if package is None or not (package.items or package.asks):
        return commands.reject(Reply(mark=mark), work, _newest_approved(work), reason)
    if not package.items:
        raise Refused("đang chờ lời của bạn, chưa có gì để từ chối; gõ: /aw %s <trả lời>" % package.asks[0].id)
    mark["code"] = package.code
    idents = [i.id for i in package.items]
    if "release" in idents or "rollback" in idents:
        raise Refused(
            "phát hành và đường lui không từ chối được; gõ: /aw phát hành không: <lý do>, hay /aw phát hành có, "
            "hay bảo agent sửa đường lui"
        )
    if "touched" in idents:
        parts = len(implement.unmarked(commands.build(work)))  # each part is asked, then why
        commands.approve(Reply([("Duyệt riêng", "no"), ("Lý do từ chối", reason)] * parts, mark), work, "touched")
        return "đã từ chối %d phần bị đụng; agent gọi `aw next`" % parts
    return "; ".join(commands.reject(Reply(mark=mark), work, target, reason) for target in _sent_back(idents))


# --- one item: `/aw <mã> <lời>` -----------------------------------------------------------------------

Action = Callable[[Dict[str, str]], str]  # given the mark, does it and says what was done

_CODE_WORD = re.compile(r"(?i)(Q|DEC|FIND|ALERT|CMT|OPS|TSK|REQ)-([0-9]{1,9})(?=[\s:]|$)")
# what starts a question, where other words would send an artifact back
_ASKS = ("tại sao", "vì sao", "sao ", "giải thích")
_SAME = ("giữ", "đúng", "như giả định")
# code -> (what the person says, the field, the value)
_VERBS: Dict[str, Tuple[Tuple[str, str, str], ...]] = {
    "FIND": (("sửa", "Choice", "fix"), ("bỏ qua", "Choice", "skip")),
    "ALERT": (("chính đáng", "Resolution", "legitimate"), ("không theo", "Resolution", "not-followed")),
    "CMT": (("sửa", "Decision", "fix"), ("trả lời", "Decision", "reply")),
    "OPS": (("việc mới", "Decision", "new-work"), ("hoàn tác", "Rollback", "yes"), ("không hoàn tác", "Rollback", "no")),
}
# code -> the word that carries a reason, the field, the value
_REASONED = {"CMT": ("bỏ qua", "Decision", "skip"), "OPS": ("bỏ", "Decision", "dismiss")}

# every command the person has at a terminal -> how they do it in a session
ROUTES: Dict[str, str] = {
    "approve": "/aw-approve",
    "approve design": "/aw-approve",
    "confirm": "/aw-approve",
    "reject": "/aw-reject <lý do>",
    "set": "/aw <mã> <lời>",
    "answer": "/aw Q-n <trả lời>",
    "choose": "/aw DEC-n <chữ> vì <lý do>",
    "continue": "/aw tiếp",
    "accept": "/aw-approve, hay /aw chấp nhận <tên>: <lời>",
    "task record": "/aw TSK-n <đã kiểm gì> | <thấy gì> | <vì sao không viết test>",
    "read-sensitive": "/aw-approve",
}


def _set(work: WorkDir, owner: str, name: str, value: str) -> Action:
    return lambda mark: commands.set_field(Reply(mark=mark), work, owner, name, value)


def _answer(work: WorkDir, qid: str, words: str) -> Action:
    def act(mark: Dict[str, str]) -> str:
        answer, differs = words, "yes"
        if words.lower() in _SAME:
            doc = commands.build(work).parsed(QUESTIONS_FILE).doc
            item = doc.item(qid) if doc is not None else None
            if item is not None:  # without it, `answer` says there is no such question
                answer, differs = item.fields.get("Assumption", ""), "no"
        return commands.answer(Reply([("Câu trả lời", answer), ("Khác giả định", differs)], mark), work, qid)

    return act


def _record(work: WorkDir, tid: str, words: str) -> Action:
    parts = [p.strip() for p in words.split("|")]
    if len(parts) != 3 or not all(parts):
        raise Refused("gõ: /aw %s <đã kiểm gì> | <thấy gì> | <vì sao không viết test>" % tid)
    answers = [("> ", line) for part in parts for line in (part, "")]
    return lambda mark: taskcmd.record(Reply(answers, mark), work, tid)


def _choose(work: WorkDir, dec: str, letter: str, reason: str) -> Action:
    if not reason:
        raise Refused("gõ: /aw %s %s vì <lý do>" % (dec, letter))
    answers = [("Phương án bạn chọn", letter), ("lý do> ", reason), ("lý do> ", "")]
    return lambda mark: commands.choose(Reply(answers, mark), work, dec)


def _send_back(work: WorkDir, ident: str, rel: str, artifact: str, words: str) -> Action:
    """Other words about an item of an artifact: what the person wants changed in it."""
    doc = commands.build(work).parsed(rel).doc
    have = [i.id for i in doc.items if i.id.startswith(ident.split("-")[0] + "-")] if doc is not None else []
    if ident not in have:
        raise Refused("không có `%s`; đang có %s" % (ident, ", ".join(have) or "không có gì"))
    return lambda mark: commands.reject(Reply(mark=mark), work, artifact, "%s: %s" % (ident, words))


def _item(work: WorkDir, ident: str, words: str) -> Optional[Action]:
    kind, low = ident.split("-")[0], words.lower()
    if kind == "Q":
        return _answer(work, ident, words)
    if kind in _VERBS:
        for said, name, value in _VERBS[kind]:
            if low == said:
                return _set(work, ident, name, value)
        offered = [said for said, _, _ in _VERBS[kind]]
        if kind in _REASONED:
            said, name, value = _REASONED[kind]
            found = re.fullmatch("(?i)%s\\s*:\\s*(.+)" % said, words)
            if found:
                return _set(work, ident, name, "%s: %s" % (value, found.group(1)))
            offered.append(said + ": <lý do>")
        raise Refused("`%s` nhận: %s" % (ident, ", ".join(offered)))
    if kind in ("REQ", "DEC") and low in ("lưu bền", "không lưu bền"):
        return _set(work, ident, "Durable", "yes" if low == "lưu bền" else "no")
    if kind == "TSK":
        if "|" in words or tasks.status(commands.build(work), ident) == tasks.WAITING:
            return _record(work, ident, words)
        if low.startswith(_ASKS) or loop.current_stage(commands.factory(work)) != "breakdown":
            return None
        return _send_back(work, ident, "task-plan.md", "task-plan", words)
    if low.startswith(_ASKS):
        return None
    if kind == "REQ":
        return _send_back(work, ident, REQUIREMENTS_FILE, "requirements", words)
    if is_high(commands.build(work)):
        found = re.fullmatch(r"(?is)([a-z])(?:\s+(?:vì\s+)?(.*))?", words)
        return _choose(work, ident, found.group(1).upper(), (found.group(2) or "").strip()) if found else None
    return _send_back(work, ident, DESIGN_FILE, "design", words)


def _keyword(work: WorkDir, words: str) -> Optional[Action]:
    low = words.lower()
    if low == "tiếp":
        return lambda mark: commands.continue_(Reply([("Gõ yes để đặt lại", "yes")], mark), work)
    risk = {"rủi ro cao": "high", "rủi ro thường": "normal"}.get(low)
    if risk is not None:
        return _set(work, HEAD, "Risk", risk)
    if low == "phát hành có":
        return _set(work, HEAD, "Release", "yes")
    found = re.fullmatch(r"(?i)phát hành không\s*:\s*(.+)", words)
    if found:
        return _set(work, HEAD, "Release", "no: " + found.group(1))
    found = re.fullmatch(r"(?i)theo dõi\s+([0-9]\S*)", words)
    if found:
        return _set(work, HEAD, "Window", found.group(1))
    found = re.fullmatch(r"(?i)chấp nhận\s+([^:]+):\s*(.+)", words)
    if found:
        answers = [("Tên người yêu cầu", found.group(1).strip()), ("> ", found.group(2)), ("> ", "")]
        return lambda mark: commands.accept(Reply(answers, mark), work)
    return None


def decide(work: WorkDir, words: str, typed: str) -> Optional[str]:
    """`/aw <words>` as a decision of the person: what was done. None when the words are no decision (a
    question, a directive in free words): the agent gets them."""
    words = unicodedata.normalize("NFC", words).strip()
    found = _CODE_WORD.match(words)
    if found is None:
        act = _keyword(work, words)
    else:
        rest = words[found.end() :].lstrip(" \t:").strip()
        ident = "%s-%s" % (found.group(1).upper(), found.group(2))
        act = _item(work, ident, rest) if rest and not rest.endswith("?") else None
    if act is None:
        return None
    sync.refuse_while_merging(work)
    return act({"via": VIA, "words": commands._typed(unicodedata.normalize("NFC", typed or words), "lệnh")})


# --- one command of the person, and the package at the end of a turn ------------------------------------


@dataclass(frozen=True)
class Answer:
    """`go_on`: the agent is called, and `text` (one line at most) is for the person. Otherwise what the
    person typed, or the end of the agent's turn, is stopped and `text` says why."""

    go_on: bool
    text: str


# The package the person saw last, and in which session. Ignored by git, and `aw guard` lets the agent
# write only its drafts.
_SHOWN = ".aw/person/%s.json"
WAIT = 5.0  # a person waits less than a command of the agent: they can stop the agent and type again
_REPRINT = "In nguyên văn khối dưới đây trong một khối ```text, đặt ở cuối câu trả lời:\n\n%s"


def _shown_file(work: WorkDir) -> Path:
    return work.git.root / (_SHOWN % work.name)


def _remember(work: WorkDir, session: str, code: str) -> None:
    write_atomic(_shown_file(work), json.dumps({"format": 1, "session": session, "code": code}) + "\n")


def _shown(work: WorkDir) -> Optional[Tuple[str, str]]:
    """(session, code) of the package shown last; None when nothing readable says so."""
    try:
        data = json.loads(_shown_file(work).read_text(encoding="utf-8"))
        return (str(data["session"]), str(data["code"])) if data["format"] == 1 else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _forget(work: WorkDir) -> None:
    try:
        _shown_file(work).unlink()
    except OSError:
        pass


def _pending(work: WorkDir) -> Optional[Package]:
    ctx = commands.build(work)
    try:
        step = loop.peek(lambda: ctx)
    except loop.NotImplementedStage:
        return None
    return current(ctx, step)


def _show(work: WorkDir, package: Package, session: str) -> str:
    _remember(work, session, package.code)
    return render(package)


def _one_line(text: str) -> str:
    return " ".join(text.split("\n"))


def _on_approve(work: WorkDir, words: str, typed: str, session: str) -> Answer:
    code = commands._typed(words, "mã") if words else ""
    package = _pending(work)
    if package is None or not package.items:
        more = "" if package is None else "; gõ /aw để xem việc đang cần"
        return Answer(False, "aw · không có gì chờ bạn duyệt" + more)
    why = ""
    if code:
        if code.upper() != package.code:
            why = "mã %s không phải của gói đang chờ" % code
    else:  # without a code: only what this person has just seen
        seen = _shown(work)
        if seen is None or not session or seen[0] != session:
            why = "gói này chưa hiện trong phiên này"
        elif seen[1] != package.code:
            why = "nội dung đã đổi từ lúc bạn xem"
        elif package.needs_code:
            why = "gói này luôn cần gõ mã"
    if why:
        return Answer(False, "aw · CHƯA duyệt: %s\n\n%s" % (why, _show(work, package, session)))
    done = approve(work, package, typed)
    _forget(work)  # what comes next has not been shown
    return Answer(True, "aw · " + done)


def _on_reject(work: WorkDir, words: str, typed: str) -> Answer:
    if not words:
        raise Refused("gõ: /aw-reject <lý do>")
    done = reject(work, _pending(work), words, typed)
    _forget(work)
    return Answer(True, "aw · " + _one_line(done))


def _on_aw(work: WorkDir, words: str, typed: str, session: str) -> Answer:
    if words:
        done = decide(work, words, typed)
        return Answer(True, "" if done is None else "aw · " + _one_line(done))
    package = _pending(work)
    if package is None:
        return Answer(True, "")
    return Answer(False, _show(work, package, session))


def command(work: WorkDir, name: str, words: str, typed: str, session: str) -> Answer:
    """`/aw`, `/aw-approve` or `/aw-reject` as the person typed it (spec SP10 §5.2)."""
    words = words.strip()
    try:
        with exclusive(work, WAIT):
            if name == "aw-approve":
                return _on_approve(work, words, typed, session)
            if name == "aw-reject":
                return _on_reject(work, words, typed)
            return _on_aw(work, words, typed, session)
    except Busy:
        again = "lệnh vừa gõ" if scan_secrets(typed) else typed
        return Answer(False, "aw · CHƯA ghi: agent đang chạy một lệnh. Bấm Esc rồi gõ lại: %s" % again)
    except Refused as e:
        return Answer(False, "aw · CHƯA ghi: %s" % e)


def _lines_of(text: str) -> List[str]:
    """`text` as compared: whole lines, no trailing spaces, no blank lines around."""
    lines = "\n".join(line.rstrip() for line in unicodedata.normalize("NFC", text).split("\n"))
    return lines.strip("\n").split("\n")


def _printed(last: str, text: str) -> bool:
    """`last` ends with `text` word for word, in a block that nothing before it hides (spec SP10 §5.3)."""
    got, want = _lines_of(last), _lines_of(text)
    head, block = got[: -len(want) - 2], got[-len(want) - 2 :]
    if block[1:-1] != want or block[0] not in ("```text", "```") or block[-1] != "```":
        return False
    before = "\n".join(head)
    return before.rfind("<!--") <= before.rfind("-->")  # no comment left open


def stop(work: WorkDir, last: str, again: bool, session: str) -> Optional[Answer]:
    """The agent ends its turn with `last` as its answer. None: let it. While something waits on the person,
    the answer must end with the package word for word; it is asked for once (`again`: it was already)."""
    cached = guard._cached_step(work.git, guard._cache_key(work, work.git))
    if cached is not None and not cached["waiting"]:
        return None
    package = _pending(work)
    if package is None:
        return None
    text = render(package)
    if _printed(last, text):
        _remember(work, session, package.code)
        return None
    if not again:
        return Answer(False, _REPRINT % text)
    named = "gói %s đang chờ bạn" % package.code if package.items else "đang chờ bạn"
    return Answer(True, "aw · %s; gõ /aw để xem" % named)

