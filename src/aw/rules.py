"""The rules a person sets once (spec SP10 §5.5): what no change may go against, small decisions the agent or the
machine may take, and approvals given for one work. Kept on the records branch, so that every work and every machine
of the repo reads the same ones; none is ever deleted, a rule that was dropped says when.

What a rule may decide is a closed list, `ALLOWED`: another entry takes a decision of its own (INV-019).
"""

from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from aw import approvals, records
from aw.console import Refused
from aw.git import Git
from aw.pointers import shown
from aw.secrets import scan_secrets
from aw.state import dumps

FORMAT = 1
CONSTRAINT, DECIDE, DELEGATE = "constraint", "decide", "delegate"
PATH = "aw/rules.json"  # on the branch `aw-records`
PATIENCE = 15  # seconds for each question to `origin`
FINDING, DURABLE = "phát hiện nên sửa", "lưu bền"
SCOPE, NEEDS, DESIGN = "phạm vi", "yêu cầu", "thiết kế"

# (kind, what) -> the targets a rule may decide, as records name them (`<target>-<n>` for one item); nothing else may
ALLOWED: Mapping[Tuple[str, str], Tuple[str, ...]] = {
    (DECIDE, FINDING): ("review-report:FIND",),
    (DECIDE, DURABLE): ("requirements:REQ", "design:DEC"),
    (DELEGATE, SCOPE): ("work-item",),
    (DELEGATE, NEEDS): ("requirements",),
    (DELEGATE, DESIGN): ("design",),
}
_SKIP, _FIX, _AGENT = "skip", "fix", "agent"
_OUTCOMES = {_SKIP: "bỏ qua", _FIX: "sửa", _AGENT: "agent chọn"}
_MAY = {FINDING: (_SKIP, _FIX, _AGENT), DURABLE: (_AGENT,)}
_HEADS = {"ràng buộc": CONSTRAINT, "tự quyết": DECIDE, "uỷ quyền": DELEGATE}
_NEVER = (
    "merge", "phát hành", "đường lui", "báo cáo rà", "lời chấp nhận", "mức rủi ro", "ngoại lệ", "lời khai",
    "file hàng rào", "mã nhạy cảm", "phụ thuộc mới", "sự cố",
)
FORMS = """các khuôn đặt được:
  ràng buộc: <một câu>
  tự quyết: phát hiện nên sửa → bỏ qua | sửa | agent chọn
  tự quyết: phát hiện nên sửa “<loại>” → bỏ qua | sửa | agent chọn
  tự quyết: lưu bền → agent chọn
  uỷ quyền: phạm vi, yêu cầu, thiết kế        (một hay nhiều mục)"""
_LIMIT = 300  # characters of a line
_ARROW = re.compile(r"\s*(?:→|->)\s*")
_TOPIC = re.compile(r"[“\"](.*)[”\"]")


@dataclass(frozen=True)
class Meaning:
    """A line, read: `what` it is about (`FINDING`, or the parts delegated), the `topic` of findings it is only for."""

    kind: str
    line: str
    what: Tuple[str, ...]
    topic: Optional[str]
    outcome: Optional[str]


@dataclass(frozen=True)
class Rule:
    number: int  # from 1, never used again
    kind: str
    line: str  # as the engine writes it
    words: str  # as the person typed it
    work: Optional[str]  # of a delegation: the one work it holds in
    by: Mapping[str, str]
    at: str
    dropped: Optional[Mapping[str, str]]  # name, email, at

    def to_dict(self) -> Dict[str, Any]:
        return {
            "number": self.number,
            "kind": self.kind,
            "line": self.line,
            "words": self.words,
            "work": self.work,
            "by": dict(self.by),
            "at": self.at,
            "dropped": None if self.dropped is None else dict(self.dropped),
        }


# --- the forms -------------------------------------------------------------------------------------------


def _plain(text: str) -> str:
    """For telling words apart: no accents, no case, single spaces."""
    flat = unicodedata.normalize("NFD", text.casefold().replace("đ", "d"))
    return " ".join("".join(c for c in flat if not unicodedata.combining(c)).split())


def _no_form(why: str) -> Refused:
    return Refused("chưa đặt luật nào: %s; %s" % (why, FORMS))


def _which(said: str, words: Sequence[str]) -> Optional[str]:
    return next((w for w in words if _plain(w) == _plain(said)), None)


def _never(said: str) -> None:
    for word in _NEVER:
        if re.search(r"\b%s\b" % re.escape(_plain(word)), _plain(said)):
            raise _no_form("“%s” không bao giờ giao được cho luật" % word)


def _decides(said: str) -> Meaning:
    left, arrow, right = said.rpartition("→") if "→" in said else said.rpartition("->")
    if not arrow:
        _never(said)
        raise _no_form("thiếu `→` và điều được chọn")
    left, right = left.strip(), right.strip()
    quoted = _TOPIC.search(left)
    topic = " ".join(quoted.group(1).split()) if quoted else None
    subject = (left[: quoted.start()] + left[quoted.end() :]).strip() if quoted else left
    what = _which(subject, tuple(_MAY))
    if what is None:
        _never(subject)
        raise _no_form("chỉ tự quyết được “%s” và “%s”" % (FINDING, DURABLE))
    if quoted and (not topic or what != FINDING):
        raise _no_form("`“<loại>”` là loại phát hiện, như `aw lessons` in ra")
    outcome = next((o for o in _MAY[what] if _plain(_OUTCOMES[o]) == _plain(right)), None)
    if outcome is None:
        raise _no_form("sau `→` ở “%s” là: %s" % (what, ", ".join(_OUTCOMES[o] for o in _MAY[what])))
    about = "%s “%s”" % (what, topic) if topic else what
    return Meaning(DECIDE, "tự quyết: %s → %s" % (about, _OUTCOMES[outcome]), (what,), topic, outcome)


def _delegates(said: str) -> Meaning:
    parts = [p for p in re.split(r"\s*,\s*|\s+(?:và|va)\s+", said.strip()) if p]
    known = [w for k, w in ALLOWED if k == DELEGATE]
    named = [_which(p, known) for p in parts]
    if not parts or None in named:
        _never(said)
        raise _no_form("uỷ quyền được: %s" % ", ".join(known))
    what = tuple(w for w in known if w in named)
    return Meaning(DELEGATE, "uỷ quyền: %s" % ", ".join(what), what, None, None)


def meaning(line: str) -> Meaning:
    """What `line` says. Refused, with the forms, when it is none of them: the engine never guesses a rule."""
    line = " ".join(unicodedata.normalize("NFC", line).split())
    if len(line) > _LIMIT:
        raise _no_form("dòng dài quá %d ký tự" % _LIMIT)
    if any(not c.isprintable() for c in line):
        raise _no_form("dòng có ký tự ẩn")
    head, colon, rest = line.partition(":")
    kind = next((k for word, k in _HEADS.items() if _plain(word) == _plain(head)), None)
    rest = rest.strip()
    if kind is None or not colon or not rest:
        raise _no_form("dòng không theo khuôn nào")
    if kind == CONSTRAINT:
        return Meaning(CONSTRAINT, "ràng buộc: %s" % rest, (), None, None)
    return _decides(rest) if kind == DECIDE else _delegates(rest)


def is_form(words: str) -> bool:
    """`words` open as a line of the forms: they are read as one, and what is wrong in them is told, not guessed."""
    head, colon, _ = unicodedata.normalize("NFC", words).partition(":")
    return bool(colon) and any(_plain(word) == _plain(head) for word in _HEADS)


def parse(line: str) -> Tuple[str, str, Optional[str]]:
    """(kind, the line as the engine writes it, the outcome of a decision: `skip` | `fix` | `agent`)."""
    found = meaning(line)
    return found.kind, found.line, found.outcome


# --- the file --------------------------------------------------------------------------------------------


def _person(data: Any, *keys: str) -> Dict[str, str]:
    if not isinstance(data, dict) or not all(isinstance(data.get(k), str) and data[k] for k in keys):
        raise ValueError
    if not all(isinstance(v, str) for v in data.values()):
        raise ValueError
    return dict(data)


def from_dict(data: Any) -> Rule:
    """ValueError when `data` is not a rule of the closed list, written as the engine writes it."""
    if not isinstance(data, dict) or type(data.get("number")) is not int or data["number"] < 1:
        raise ValueError
    if not all(isinstance(data.get(k), str) for k in ("kind", "line", "words", "at")) or approvals.moment(data["at"]) is None:
        raise ValueError
    try:
        kind, line, _ = parse(data["line"])
    except Refused:
        raise ValueError from None
    if scan_secrets("%s\n%s" % (data["line"], data["words"])):  # it would be printed (INV-015)
        raise ValueError
    work = data.get("work")
    if (kind, line) != (data["kind"], data["line"]) or (isinstance(work, str) and bool(work)) != (kind == DELEGATE):
        raise ValueError
    dropped = None if data.get("dropped") is None else _person(data["dropped"], "name", "email", "at")
    if dropped is not None and approvals.moment(dropped["at"]) is None:
        raise ValueError
    return Rule(data["number"], kind, line, data["words"], work, _person(data.get("by"), "name", "email"), data["at"], dropped)


def _read(text: Optional[str]) -> List[Rule]:
    if text is None:
        return []
    try:
        data = json.loads(text)
        if data["format"] != FORMAT or not isinstance(data["rules"], list):
            raise ValueError
        found = [from_dict(item) for item in data["rules"]]
        if [r.number for r in found] != list(range(1, len(found) + 1)):  # none goes missing, none comes twice
            raise ValueError
    except (ValueError, KeyError, TypeError, RecursionError):
        raise Refused(
            "không đọc được file luật (`%s` trên nhánh `%s`), nên không luật nào có hiệu lực; xem lần sửa cuối bằng `git log -p %s -- %s`"
            % (PATH, records.RECORDS_BRANCH, records.RECORDS_BRANCH, PATH)
        ) from None
    return found


def _written(found: Sequence[Rule]) -> str:
    return dumps({"format": FORMAT, "rules": [r.to_dict() for r in found]})


def load(git: Git) -> List[Rule]:
    """Every rule ever set, as of the last fetch; [] when there is none. Refused when the file cannot be read."""
    return _read(records.text(git, PATH))


def join(mine: str, theirs: str) -> str:
    """The rules of two machines that did not know of each other: theirs, then those of `mine` they do not have,
    with numbers that are free. What was dropped on either side is dropped."""
    out = _read(theirs)
    for rule in _read(mine):
        same = next((k for k, r in enumerate(out) if (r.line, r.words, r.work, r.at) == (rule.line, rule.words, rule.work, rule.at)), None)
        if same is None:
            out.append(Rule(len(out) + 1, rule.kind, rule.line, rule.words, rule.work, rule.by, rule.at, rule.dropped))
        elif out[same].dropped is None:
            out[same] = _with(out[same], rule.dropped)
    return _written(out)


def _with(rule: Rule, dropped: Optional[Mapping[str, str]]) -> Rule:
    return Rule(rule.number, rule.kind, rule.line, rule.words, rule.work, rule.by, rule.at, dropped)


# --- which hold ------------------------------------------------------------------------------------------


def standing(found: Sequence[Rule], work: str, at: Optional[str] = None) -> List[Rule]:
    """The rules that hold in `work`: now, or at the moment `at`. None at a moment that cannot be read."""
    when: Optional[datetime] = None
    if at is not None:
        when = approvals.moment(at)
        if when is None:
            return []
    out = []
    for rule in found:
        since, until = approvals.moment(rule.at), approvals.moment(rule.dropped["at"]) if rule.dropped is not None else None
        if rule.work not in (None, work) or since is None:
            continue
        if rule.dropped is None if when is None else since <= when and (rule.dropped is None or (until is not None and when < until)):
            out.append(rule)
    return out


def refresh(git: Git, timeout: int = PATIENCE) -> Optional[str]:
    """Get the rules other machines set; why they could not be had. Not waited for long: the work is locked meanwhile,
    and the rules of the last fetch are there."""
    return records.refresh(git, timeout)


def constraints(git: Git, work: str) -> List[Rule]:
    """What no change of `work` may go against now. Refused when the rules cannot be read."""
    return [r for r in standing(load(git), work) if r.kind == CONSTRAINT]


def noted(found: Sequence[Rule]) -> List[Dict[str, str]]:
    """`found` as a round keeps them: by what they say and when they were set, for a number changes when the rules of
    two machines are joined."""
    return [{"line": r.line, "at": r.at} for r in found]


def of_notes(git: Git, notes: Sequence[Any]) -> List[Rule]:
    """The rules of these notes, dropped since or not; Refused when one is not to be had."""
    have, out = load(git), []
    for note in notes:
        rule = next((r for r in have if isinstance(note, dict) and (r.line, r.at) == (note.get("line"), note.get("at"))), None)
        if rule is None:
            said = shown(str(note.get("line"))) if isinstance(note, dict) else "?"
            raise Refused("không thấy luật `%s` ở nhánh `%s` của máy này; chạy `aw rule` để lấy bản mới" % (said, records.RECORDS_BRANCH))
        out.append(rule)
    return out


_TITLE = ["", "## Constraints of the person", ""]


def constraint_lines(found: Sequence[Rule], told: str) -> List[str]:
    """The section of a package; none when there is no constraint. `told`: what its reader does about them."""
    return _TITLE + ["- luật %d: %s" % (r.number, r.line.partition(": ")[2]) for r in found] + ["", told] if found else []


def for_work(git: Git, work: str) -> List[str]:
    """The section of the package of who makes the change. Rules that cannot be read stop them: they may hold one."""
    try:
        found = constraints(git, work)
    except Refused as e:
        return _TITLE + ["- %s" % e, "", "Dừng và nói với người."]
    return constraint_lines(found, "Không làm được mà không trái một luật thì dừng và nói với người; hai luật trái nhau cũng vậy.")


def for_judge(git: Git, work: str) -> List[str]:
    try:
        found = constraints(git, work)
    except Refused:
        return []  # whoever does the work was stopped by it already
    return constraint_lines(found, "Thấy artifact trái một luật thì nêu ở `note` của capability gần nhất; luật không đổi điều một capability đòi.")


def _about(found: Sequence[Rule], topic: str) -> List[Tuple[Rule, Optional[str]]]:
    """The rules that speak of a finding of this kind, with their outcomes: those for the kind itself, else for all."""
    read = [(r, meaning(r.line)) for r in found if r.kind == DECIDE]
    about = [(r, m) for r, m in read if m.what == (FINDING,)]
    own = [(r, m.outcome) for r, m in about if m.topic is not None and _plain(m.topic) == _plain(topic)]
    return own or [(r, m.outcome) for r, m in about if m.topic is None]


def opposed(found: Sequence[Rule], topic: str) -> Optional[Tuple[Rule, Rule]]:
    """Two rules that say different things of a finding of this kind: set on two machines that did not know of each
    other, as one machine refuses the second."""
    about = _about(found, topic)
    return next(((about[0][0], r) for r, outcome in about if outcome != about[0][1]), None)


def for_finding(found: Sequence[Rule], topic: str) -> Optional[Rule]:
    """The rule that decides a finding of this kind; None too when two oppose each other: the person decides."""
    about = _about(found, topic)
    return about[0][0] if about and opposed(found, topic) is None else None


def opposed_as(pair: Tuple[Rule, Rule]) -> str:
    return "luật %d và luật %d trái nhau, nên không luật nào quyết; thu hồi một: `/aw-rule bỏ <số>`" % (pair[0].number, pair[1].number)


def _clash(found: Sequence[Rule], new: Meaning) -> None:
    for rule in found:
        old = meaning(rule.line)
        if old.line == new.line:
            raise Refused("đã có luật %d: %s" % (rule.number, rule.line))
        same_topic = _plain(old.topic or "") == _plain(new.topic or "")
        if new.kind == old.kind == DECIDE and old.what == new.what and same_topic and old.outcome != new.outcome:
            raise Refused("trái luật %d (%s); thu hồi nó trước: `/aw-rule bỏ %d`" % (rule.number, rule.line, rule.number))


def check(git: Git, line: str, work: str) -> Meaning:
    """`line` read, when it could be set in `work` now; Refused with why otherwise. Nothing is written."""
    new = meaning(line)
    if scan_secrets(new.line):
        raise Refused("luật giống một secret nên không ghi (không in lại)")
    _clash(standing(load(git), work), new)
    return new


# --- set and drop, only for the commands of a person ------------------------------------------------------


def _update(git: Git, change: Any, message: str, kept: List[Rule]) -> Tuple[Rule, Optional[str]]:
    """The rule `change` left in `kept`, under the number it has in the file, and why it is not on `origin`.
    Refused when it could not even be written here."""
    said = records.update(git, PATH, change, message)
    rule = kept[0]
    here = next((r for r in load(git) if (r.at, r.line, r.words, r.dropped) == (rule.at, rule.line, rule.words, rule.dropped)), None)
    if here is None:
        raise Refused("chưa ghi được: %s" % said)
    return here, said if git.has_origin() else None


def add(git: Git, line: str, words: str, work: Optional[str], by: Mapping[str, str]) -> Tuple[Rule, Optional[str]]:
    """Set a rule: the rule as kept, and why it did not get to `origin` (None when it did). A delegation holds in
    `work` alone, any other rule in every work."""
    new = meaning(line)
    if scan_secrets("%s\n%s" % (new.line, words)):
        raise Refused("luật giống một secret nên không ghi (không in lại)")
    if new.kind == DELEGATE and not work:
        raise Refused("uỷ quyền là của một việc: gõ trong phiên ở worktree của việc đó")
    kept: List[Rule] = []

    def change(old: Optional[str]) -> str:
        found = _read(old)
        _clash(standing(found, work or ""), new)
        mark = approvals.record("confirm", "rule", "", by, after=max((m for r in found for m in [approvals.moment(r.at)] if m), default=None))
        rule = Rule(len(found) + 1, new.kind, new.line, words, work if new.kind == DELEGATE else None, dict(by), mark.at, None)
        kept[:] = [rule]
        return _written([*found, rule])

    return _update(git, change, "aw: đặt luật", kept)


def drop(git: Git, number: int, by: Mapping[str, str]) -> Tuple[Rule, Optional[str]]:
    """Take a rule back, from now on: what it decided before stands."""
    kept: List[Rule] = []

    def change(old: Optional[str]) -> str:
        found = _read(old)
        rule = one(found, number)
        mark = approvals.record("confirm", "rule", "", by, after=approvals.moment(rule.at))
        kept[:] = [_with(rule, {"name": by["name"], "email": by["email"], "at": mark.at})]
        return _written([kept[0] if r.number == number else r for r in found])

    return _update(git, change, "aw: thu hồi luật %d" % number, kept)


def one(found: Sequence[Rule], number: int) -> Rule:
    """The rule of that number, still in force; Refused otherwise."""
    rule = next((r for r in found if r.number == number), None)
    if rule is None:
        raise Refused("không có luật %d; `aw rule` liệt kê các luật" % number)
    if rule.dropped is not None:
        raise Refused("luật %d đã thu hồi rồi" % number)
    return rule


# --- how it is told --------------------------------------------------------------------------------------


def told(rule: Rule) -> str:
    where = " (chỉ việc %s)" % rule.work if rule.work is not None else ""
    return "%d. %s%s" % (rule.number, rule.line, where)


def _reach(why: Optional[str]) -> str:
    return "" if why is None else " Mới ghi ở máy này, chưa lên `origin`: %s. Lần ghi sau lên `%s` sẽ mang nó theo." % (why, records.RECORDS_BRANCH)


def set_as(rule: Rule, why: Optional[str]) -> str:
    return "Đã đặt luật %s.%s Thu hồi: `/aw-rule bỏ %d`." % (told(rule), _reach(why), rule.number)


def dropped_as(rule: Rule, why: Optional[str]) -> str:
    return "Đã thu hồi luật %s. Điều nó đã quyết vẫn giữ.%s" % (told(rule), _reach(why))


def listing(git: Git) -> str:
    """The rules in force, as `origin` has them when it can be asked."""
    why = refresh(git)
    old = [] if why is None else ["chưa lấy được bản mới từ `origin` (%s); danh sách theo lần lấy trước" % why]
    return "\n".join([*old, text(load(git))])


def text(found: Sequence[Rule]) -> str:
    """The rules that hold in any work, for a person."""
    now = [r for r in found if r.dropped is None]
    if not now:
        return "Chưa có luật nào. Đặt bằng lời: gõ `/aw-rule <điều bạn muốn>` ở phiên của một việc, hay theo %s" % FORMS
    topics = ["\0", *(m.topic for m in (meaning(r.line) for r in now) if m.topic is not None)]  # none is called `\0`
    pairs = {opposed_as(pair): None for pair in (opposed(now, t) for t in topics) if pair is not None}
    return "\n".join(["Luật đang có hiệu lực:"] + ["  " + told(r) for r in now] + list(pairs) + ["Thu hồi: gõ `/aw-rule bỏ <số>`, hay `aw rule drop <số>` ở terminal."])
