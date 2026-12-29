"""`aw lessons` (spec SP20): what the person keeps choosing and keeps sending back, over the works of the repo, as rules
they may want to set. Reads only. Nothing here takes effect: a rule is the person's word, never the engine's guess.

The engine counts, it does not understand: a choice made again and again is a number; the reasons of rejections are shown
as they were typed, those that are nearly the same put together.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from typing import Any, Dict, List, Sequence, Tuple

from aw import approvals, journal, judge, stats, work
from aw.checks.require import QUESTIONS_FILE
from aw.formats import review_number, review_path, spec_for
from aw.formats.read import Item, parse
from aw.formats.review import BLOCK, MACHINE
from aw.git import Git
from aw.store import ROOT

FORMAT = "aw-lessons/1"
TIMES, WORKS, SHARE = 5, 3, 0.9  # a choice is a habit from: how often, in how many works, how much of the time the same
_ALIKE = 0.75  # of two reasons, for `SequenceMatcher`
_CHOICES = {"skip": "bỏ qua", "fix": "sửa"}
_BY_AGENT = "phát hiện nên sửa do agent rà nêu"
_NUMBER = re.compile(r"[0-9]+")
_MARKED = re.compile(r"\b[0-9a-f]{7,64}\b|\([^)]*\)|[0-9]+")  # what makes two reasons for the same thing look different
_PLACE = re.compile(r" ở .*|:.*")


@dataclass
class Habit:
    """What the person chose for one kind of finding. `chosen`: choice -> (work, item) of each time."""

    kind: str
    chosen: Dict[str, List[Tuple[str, str]]] = field(default_factory=dict)

    @property
    def times(self) -> int:
        return sum(len(x) for x in self.chosen.values())

    @property
    def usual(self) -> str:
        return max(sorted(self.chosen), key=lambda c: len(self.chosen[c]))

    @property
    def works(self) -> int:
        """How many works the usual choice was made in: one work with many findings is no habit."""
        return len({name for name, _ in self.chosen[self.usual]})

    @property
    def steady(self) -> bool:
        return self.times >= TIMES and self.works >= WORKS and len(self.chosen[self.usual]) >= SHARE * self.times


@dataclass
class Reason:
    """Words of the person: `said` is the first time, `where` every time (work, artifact)."""

    said: str
    where: List[Tuple[str, str]]


@dataclass
class Lessons:
    works: int = 0
    habits: List[Habit] = field(default_factory=list)
    rejected: List[Reason] = field(default_factory=list)
    corrected: List[Reason] = field(default_factory=list)  # answers that were not what the agent assumed


# --- reading ----------------------------------------------------------------------------------------


def _items(git: Git, name: str, commit: str, rel: str) -> List[Item]:
    raw, spec = git.show(commit, "%s/%s/%s" % (ROOT, name, rel)), spec_for(rel)
    return parse(spec, raw.decode("utf-8", "replace"), rel)[0].items if raw is not None and spec is not None else []


def _findings(git: Git, name: str, commit: str) -> Dict[str, Item]:
    """The findings of the work, each as the last report that has it."""
    folder = "%s/%s/" % (ROOT, name)
    numbers = [review_number(path[len(folder) :]) for path in git.ls(commit, folder.rstrip("/"))]
    return {i.id: i for n in sorted(n for n in numbers if n is not None) for i in _items(git, name, commit, review_path(n)) if i.id.startswith("FIND-")}


def _kind(item: Item) -> str:
    """The kind of a finding, for counting: a finding of the machine by its title without the place and the numbers; those
    of the reviewing agent are one kind, as only a reader could tell them apart."""
    if item.fields.get("By") != MACHINE:
        return _BY_AGENT
    return _NUMBER.sub("…", _PLACE.sub("", item.title)).strip()


def _choices(records: Sequence[approvals.Record]) -> Dict[str, str]:
    """FIND id -> what the person chose, the newest word for each."""
    out: Dict[str, str] = {}
    for record in sorted(records, key=lambda r: r.at):
        values = record.extra.get("values")
        for key, value in values.items() if isinstance(values, dict) else ():
            owner, _, name = str(key).rpartition(".")
            if name == "Choice" and owner.startswith("FIND-") and value in _CHOICES:
                out[owner] = str(value)
    return out


def _same(one: str, other: str) -> bool:
    left, right = (" ".join(_MARKED.sub(" ", x).casefold().split()) for x in (one, other))
    return left == right or SequenceMatcher(None, left, right, autojunk=False).ratio() >= _ALIKE


def _add(found: List[Reason], said: str, name: str, target: str) -> None:
    for reason in found:
        if reason.where[0][1] == target and _same(reason.said, said):
            reason.where.append((name, target))
            return
    found.append(Reason(said, [(name, target)]))


def read(git: Git) -> Lessons:
    """Every work of the repo, by name: as its branch has it, else as the branch checked out here does."""
    found = Lessons()
    habits: Dict[str, Habit] = {}
    for status in work.status(git):
        commit = stats.ref(git, status.name)
        if commit is None:
            continue
        found.works += 1
        name, records = status.name, stats.records(git, status.name, commit)
        findings = _findings(git, name, commit)
        for ident, choice in _choices(records).items():
            item = findings.get(ident)
            if item is not None and item.fields.get("Level") != BLOCK:  # what blocks can be left to no rule (spec SP10 §5.5)
                kind = _kind(item)
                habits.setdefault(kind, Habit(kind)).chosen.setdefault(choice, []).append((name, ident))
        questions = {i.id: i for i in _items(git, name, commit, QUESTIONS_FILE)}
        for record in records:
            if record.kind == "reject" and (record.note or "").strip():
                _add(found.rejected, judge._said(record.note), name, record.target)
            elif record.extra.get("differs") == "yes" and record.target in questions:
                asked = questions[record.target]
                said = "%s → giả định: %s; bạn trả lời: %s" % (asked.body, asked.fields.get("Assumption", ""), asked.fields.get("Answer", ""))
                found.corrected.append(Reason(judge._said(said), [(name, record.target)]))
    found.habits = sorted(habits.values(), key=lambda h: (not h.steady, -h.times, h.kind))
    found.rejected.sort(key=lambda r: -len(r.where))
    return found


def hint(git: Git) -> List[str]:
    """One line for the end of a work, when there is a habit to look at. Never stops the step it is said with."""
    try:
        steady = [h for h in read(git).habits if h.steady]
    except Exception as e:  # noqa: BLE001 — a hint is worth no failure
        journal.crash(e)
        return []
    return ["có %d lựa chọn bạn lặp lại qua nhiều việc: `aw lessons` in luật đề xuất" % len(steady)] if steady else []


# --- how it is told ---------------------------------------------------------------------------------


def rule(habit: Habit) -> str:
    """The rule the habit suggests, in the words of spec SP10 §5.5."""
    what = "tự bỏ qua, ghi lý do" if habit.usual == "skip" else "tự sửa, không hỏi"
    return "%s thì %s" % (habit.kind[:1].lower() + habit.kind[1:], what)


def _places(where: Sequence[Tuple[str, str]]) -> str:
    """The works, each with its items; the first few, and how many more."""
    grouped: Dict[str, "Counter[str]"] = {}
    for name, item in where:
        grouped.setdefault(name, Counter())[item] += 1
    said = []
    for name, items in list(grouped.items())[:3]:
        listed = ["%s ×%d" % pair if pair[1] > 1 else pair[0] for pair in items.items()]
        more = " và %d mục nữa" % (len(listed) - 4) if len(listed) > 4 else ""
        said.append("%s: %s%s" % (name, ", ".join(listed[:4]), more))
    return "; ".join(said) + ("; và %d việc nữa" % (len(grouped) - 3) if len(grouped) > 3 else "")


def _habit(habit: Habit) -> List[str]:
    usual = habit.chosen[habit.usual]
    out = ["  %s: %s %d/%d lần, ở %d việc" % (habit.kind, _CHOICES[habit.usual], len(usual), habit.times, habit.works)]
    other = [pair for choice, pairs in sorted(habit.chosen.items()) if choice != habit.usual for pair in pairs]
    if other:
        out.append("    khác đi: %s" % _places(other))
    if habit.steady:
        out.append("    luật đề xuất (tự quyết): “%s”" % rule(habit))
        if habit.usual == "skip":
            out.append("    hay là: phát hiện loại này không đáng nêu, thì sửa chỗ sinh ra nó thay vì đặt luật")
    return out


def _reasons(found: Sequence[Reason]) -> List[str]:
    out = []
    for reason in found:
        out.append("  %s%s" % (_places(reason.where), " (gần cùng một lời)" if len(reason.where) > 1 else ""))
        out.append("    “%s”" % reason.said)
    return out


def text(found: Lessons) -> str:
    if not (found.habits or found.rejected or found.corrected):
        return "đã đọc %d việc: chưa có lựa chọn, lần từ chối hay câu trả lời khác giả định nào để rút ra" % found.works
    out = ["Rút từ %d việc. Chưa điều nào ở đây có hiệu lực: luật chỉ do bạn đặt." % found.works]
    if found.habits:
        out += ["", "LỰA CHỌN CỦA BẠN · đủ %d lần, ở %d việc, giống nhau từ %d%% thì thành luật đề xuất" % (TIMES, WORKS, round(SHARE * 100))]
        out += [line for habit in found.habits for line in _habit(habit)]
    if found.rejected:
        out += ["", "BẠN TỪ CHỐI VÌ · lặp lại thì đáng thành một ràng buộc"] + _reasons(found.rejected)
    if found.corrected:
        out += ["", "BẠN TRẢ LỜI KHÁC GIẢ ĐỊNH · agent đã đoán sai những điều này"] + _reasons(found.corrected)
    out += [
        "",
        "Đặt một ràng buộc hôm nay: viết nó vào một file của repo, nêu file đó ở `## Stage documents` của `aw/repo.md` cho",
        "các stage cần đọc, rồi `aw approve declaration`. Luật tự quyết phải chờ `/aw-rule` (SP10c).",
    ]
    return "\n".join(out)


def as_json(found: Lessons) -> Dict[str, Any]:
    def said(reasons: Sequence[Reason]) -> List[Dict[str, Any]]:
        return [{"said": r.said, "where": [list(x) for x in r.where]} for r in reasons]

    return {
        "format": FORMAT,
        "works": found.works,
        "habits": [
            {"kind": h.kind, "chosen": {c: [list(x) for x in pairs] for c, pairs in h.chosen.items()}, "rule": rule(h) if h.steady else None}
            for h in found.habits
        ],
        "rejected": said(found.rejected),
        "corrected": said(found.corrected),
    }
