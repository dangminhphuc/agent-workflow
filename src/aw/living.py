"""`aw spec` (spec SP23): what the system is held to today, read from the works that are in the code checked out here.

Nothing is written down a second time, so nothing has to be kept up: each requirement comes from the work that brought
it, with the tests and the code its review pointed at, and whether those are still there. The engine cannot tell that a
later work changed its mind about an earlier requirement; it can tell that what kept the requirement is gone.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

from aw import work
from aw.checks.require import REQUIREMENTS_FILE
from aw.formats import review_number, review_path, spec_for
from aw.formats.read import Doc, parse
from aw.formats.review import NONE
from aw.git import Git
from aw.judge import _said
from aw.pointers import split_list
from aw.store import ROOT

FORMAT = "aw-spec/1"
CHANGE_FILE = "change.md"
KEPT, CHANGED, GONE, UNSEEN = "kept", "changed", "gone", "unseen"
_SAYS = {CHANGED: "mã đã đổi sau lượt rà", GONE: "không còn", UNSEEN: "không đọc được"}
_CODE = re.compile(r"(.+)#L([1-9][0-9]*)(?:-L([1-9][0-9]*))?")
_FEW = 3


@dataclass
class Pointer:
    ref: str  # `test:<file>::<name>` or `code:<file>#L…`
    path: str
    state: str  # KEPT, CHANGED, GONE; UNSEEN: what the review saw is not in the history here


@dataclass
class Requirement:
    work: str
    id: str
    title: str
    body: str
    fields: Dict[str, str]
    criteria: str
    verdict: str  # of the last review; `none` when no review has said
    pointers: List[Pointer] = field(default_factory=list)

    @property
    def tests(self) -> List[Pointer]:
        return [p for p in self.pointers if p.ref.startswith("test:")]

    @property
    def loose(self) -> bool:
        """Nothing keeps it any more: it had tests, and every one is gone; or it had none, and its code is gone."""
        held = self.tests or self.pointers
        return bool(held) and all(p.state == GONE for p in held)

    def about(self, wanted: str) -> bool:
        """Whether `wanted` is a file or folder it rests on, or words of it."""
        place = wanted.strip("/")
        if any(p.path == place or p.path.startswith(place + "/") for p in self.pointers):
            return True
        said = " ".join([self.work, self.title, self.body, self.criteria, *self.fields.values()]).casefold()
        return wanted.casefold() in said


# --- reading ----------------------------------------------------------------------------------------


def _text(git: Git, commit: str, path: str) -> Optional[str]:
    raw = git.show(commit, path)
    return raw.decode("utf-8", "replace") if raw is not None else None


def _doc(git: Git, commit: str, name: str, rel: str) -> Optional[Doc]:
    text, spec = _text(git, commit, "%s/%s/%s" % (ROOT, name, rel)), spec_for(rel)
    return parse(spec, text, rel)[0] if text is not None and spec is not None else None


def _refs(cell: str) -> List[str]:
    return [r for r in (part.strip("`") for part in split_list(cell)) if r.startswith(("test:", "code:"))]


def _pointer(git: Git, ref: str, now: str, then: Optional[str]) -> Optional[Pointer]:
    """`then`: the commit that brought the review in, whose files are those the review saw."""
    kind, _, rest = ref.partition(":")
    if kind == "test":
        path, _, name = rest.partition("::")
        text = _text(git, now, path)
        return Pointer(ref, path, KEPT if text is not None and name.partition("[")[0] in text else GONE)
    found = _CODE.fullmatch(rest)
    if found is None:
        return None
    path, first, last = found.group(1), int(found.group(2)), int(found.group(3) or found.group(2))
    text, seen = _text(git, now, path), _text(git, then, path) if then is not None else None
    if text is None:
        return Pointer(ref, path, GONE)
    lines = [line.rstrip() for line in (seen or "").splitlines()[first - 1 : last]]
    if not any(lines):
        return Pointer(ref, path, UNSEEN)
    here = "\n%s\n" % "\n".join(line.rstrip() for line in text.splitlines())
    return Pointer(ref, path, KEPT if "\n%s\n" % "\n".join(lines) in here else CHANGED)  # moved up or down is not changed


def _of(git: Git, name: str, commit: str) -> List[Requirement]:
    doc = _doc(git, commit, name, REQUIREMENTS_FILE)
    if doc is None:
        return []
    folder = "%s/%s" % (ROOT, name)
    rounds = [n for n in (review_number(p[len(folder) + 1 :]) for p in git.ls(commit, folder)) if n is not None]
    report, then = None, None
    if rounds:
        rel = review_path(max(rounds))
        report = _doc(git, commit, name, rel)
        then = git.run("log", "-1", "--format=%H", commit, "--", "%s/%s" % (folder, rel)).strip() or None
    said = {row["Requirement"].strip("`"): row for row in (report.tables.get("Verdicts", []) if report is not None else [])}
    change = _doc(git, commit, name, CHANGE_FILE)
    kept: Dict[str, List[str]] = {}
    for row in change.tables.get("Tests", []) if change is not None else []:
        kept.setdefault(row["Requirement"].strip("`"), []).extend(_refs(row["Test"]))
    out = []
    for item in doc.items:
        if not item.id.startswith("REQ-"):
            continue
        row = said.get(item.id, {})
        refs = list(dict.fromkeys(kept.get(item.id, []) + _refs(row.get("Pointers", ""))))
        criteria = item.subsections.get("Criteria", "").strip()
        found = Requirement(name, item.id, item.title, item.body.strip(), dict(item.fields), criteria, row.get("Verdict", NONE))
        found.pointers = [p for p in (_pointer(git, r, commit, then) for r in refs) if p is not None]
        out.append(found)
    return out


def read(git: Git) -> List[Requirement]:
    """The requirements of every work whose files are in `HEAD`, oldest work first. A work still on its own branch is no
    part of the system yet."""
    commit = git.head("HEAD")
    if commit is None:
        return []
    names = sorted({p.split("/")[2] for p in git.ls(commit, ROOT) if p.endswith("/" + REQUIREMENTS_FILE) and p.count("/") == 3})
    return [r for name in names if work._is_name(name) for r in _of(git, name, commit)]


# --- how it is told ---------------------------------------------------------------------------------


def _count(pointers: Sequence[Pointer], what: str) -> str:
    gone = sum(1 for p in pointers if p.state == GONE)
    return "%d %s%s" % (len(pointers), what, ", %d không còn" % gone if gone else "")


def _state(r: Requirement) -> str:
    said = [] if r.verdict == "met" else ["chưa rà" if r.verdict == NONE else "lượt rà cuối: %s" % r.verdict]
    said.append(_count(r.tests, "test") if r.tests else "không có test")
    changed = sum(1 for p in r.pointers if p.state == CHANGED)
    if changed:
        said.append("%d chỗ mã đã đổi sau lượt rà" % changed)
    return ", ".join(said)


def _line(r: Requirement) -> str:
    return "%s %s %s (%s)" % ("!" if r.loose else "-", r.id, _said(r.title), _state(r))


def _whole(r: Requirement) -> List[str]:
    out = ["", _line(r), "  việc: %s" % r.work]
    out += ["  %s" % _said(line) for line in r.body.splitlines() if line.strip()]
    for key in ("Property", "Target"):
        if r.fields.get(key, NONE) not in ("", NONE):
            out.append("  %s: %s" % ("tính chất" if key == "Property" else "mục tiêu", _said(r.fields[key])))
    out += ["  tiêu chí:"] + ["    %s" % _said(line) for line in r.criteria.splitlines() if line.strip()] if r.criteria else []
    out += ["  %s%s" % (p.ref, " — %s" % _SAYS[p.state] if p.state in _SAYS else "") for p in r.pointers]
    return out


def text(found: Sequence[Requirement], wanted: Optional[str]) -> str:
    if wanted is not None:
        about = [r for r in found if r.about(wanted)]
        if not about:
            return "không yêu cầu nào của %d yêu cầu đã đọc nói tới `%s`" % (len(found), wanted)
        out = ["%d yêu cầu dựa vào `%s` hay nói tới nó; việc mới hơn ở dưới, và có thể đã thay lời việc cũ." % (len(about), wanted)]
        return "\n".join(out + [line for r in about for line in _whole(r)])
    if not found:
        return "chưa có việc nào ở nhánh này có yêu cầu"
    loose = [r for r in found if r.loose]
    out = ["%d yêu cầu từ %d việc đã có trong nhánh này. Đọc lại từ hồ sơ mỗi lần chạy, không file nào phải giữ cho khớp." % (len(found), len({r.work for r in found}))]
    if loose:
        out.append("! %d yêu cầu không còn gì giữ: test hay mã của chúng đã mất. Còn đúng thì thêm test, hết đúng thì thôi." % len(loose))
    name = None
    for r in found:
        if r.work != name:
            name = r.work
            out += ["", name]
        out.append(_line(r))
    return "\n".join(out + ["", "Xem đủ lời, tiêu chí và test: `aw spec <file, thư mục hay chữ cần tìm>`."])


def as_json(found: Sequence[Requirement], wanted: Optional[str]) -> Dict[str, Any]:
    def one(r: Requirement) -> Dict[str, Any]:
        pointers = [{"ref": p.ref, "state": p.state} for p in r.pointers]
        return {"work": r.work, "id": r.id, "title": _said(r.title), "verdict": r.verdict, "loose": r.loose, "pointers": pointers}

    return {"format": FORMAT, "requirements": [one(r) for r in found if wanted is None or r.about(wanted)]}
