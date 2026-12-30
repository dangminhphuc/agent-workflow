"""What the person says about a work once its scope is approved (spec SP10 §5.4, SP10b).

`/aw <words>` becomes a `DIR-n` of `directives.md`, letter for letter, written by the engine. The agent only says what
the words are and which items they touch (`aw directive`). Where a directive stands is worked out from the saved files
each time, never kept: that the agent has not read it, that the person has to agree first, that it is being done, that
it is done.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Tuple

from aw import approvals, tasks
from aw.checks import Context, approval_problem, build
from aw.checks.breakdown import TASKS_FILE
from aw.checks.design import DESIGN_FILE
from aw.checks.require import REQUIREMENTS_FILE
from aw.console import Console, Refused
from aw.formats import DIRECTIVES
from aw.formats.directives import CANCEL, CHANGE, MEANINGS, NEW_WORK, PAUSE, QUESTION, SOURCE, UNKNOWN
from aw.formats.read import Doc, Item, parse
from aw.pointers import shown, split_list
from aw.secrets import mask_pii, scan_secrets
from aw.state import State
from aw.store import WorkDir, quoted, save_files, save_state
from aw.text import digest, normalise_str
from aw.work import masking

FILE = "directives.md"
PREFIX = "DIR"
PAUSED = "paused"  # state.other: {"at", "words"} while the person lets the work rest
# state.other: id -> {"sha": of the words as the engine wrote them; "not": the readings the person said are wrong;
# "source": the source they became; "objected": the agent had its say once}
KEPT = "directives"
NONE = "none"
OBJECTION_LIMIT = 200  # characters
CITED = 400  # characters of the words in a reason; `directives.md` has them all
NEW, ASK, DOING, DONE = "new", "ask", "doing", "done"
WORDS = ("confirm", "reject")  # the person's word on what a directive would do
# the prefix of an item a directive may touch -> its artifact; a whole artifact may be named too
_ON = {"REQ": "requirements", "DEC": "design", "DES": "design", "TSK": "task-plan"}
_FILES = {"requirements": REQUIREMENTS_FILE, "design": DESIGN_FILE, "task-plan": TASKS_FILE}
ARTIFACTS = ("work-item", *_FILES)
_ITEM = re.compile(r"(REQ|DEC|DES|TSK)-[1-9][0-9]{0,8}")
TOUCHABLE = tuple(p + "-" for p in _ON)
_FORM = "`REQ-n`, `DEC-n`, `DES-n`, `TSK-n`, hay cả file: " + ", ".join("`%s`" % a for a in ARTIFACTS)


@dataclass(frozen=True)
class Cost:
    """What following a directive undoes: the approvals in force it ends, and the finished tasks to do again."""

    marks: List[str]
    tasks: List[str]


# --- reading ----------------------------------------------------------------------------------------


def _doc(ctx: Context) -> Optional[Doc]:
    parsed = ctx.parsed(FILE)
    return parsed.doc if parsed.error is None else None


def items(ctx: Context) -> List[Item]:
    """The directives, oldest first."""
    doc = _doc(ctx)
    return [] if doc is None else [i for i in doc.items if i.id.startswith(PREFIX + "-")]


def item(ctx: Context, ident: str) -> Optional[Item]:
    return next((i for i in items(ctx) if i.id == ident), None)


def words(found: Item) -> str:
    """The words of the person, without the marks of the quotation."""
    return "\n".join(line[2:] if line.startswith("> ") else line.lstrip(">") for line in found.body.split("\n"))


def meaning(found: Item) -> str:
    return found.fields.get("Meaning", UNKNOWN)


def on(found: Item) -> List[str]:
    """The items and artifacts it touches. What is neither came by hand: `INV-015` tells of that."""
    return [o for o in split_list(found.fields.get("On", NONE)) if o in ARTIFACTS or _ITEM.fullmatch(o)]


def as_is(found: Item) -> List[str]:
    """The artifacts the agent saved again as they were: it finds nothing to change there for these words."""
    return [a for a in split_list(found.fields.get("Unchanged", NONE)) if a in ARTIFACTS]


def _kept(state: State) -> Dict[str, Any]:
    found = state.other.get(KEPT)
    return found if isinstance(found, dict) else {}


def intact(ctx: Context, found: Item) -> bool:
    """The words are as the engine wrote them."""
    entry = _kept(ctx.state).get(found.id)
    return isinstance(entry, dict) and entry.get("sha") == digest(found.body)


def _against(found: Item) -> Dict[str, str]:
    """artifact -> its version when the words were read."""
    pairs = (e.partition("@") for e in split_list(found.fields.get("Against", NONE)))
    return {name: version for name, at, version in pairs if at}


def touched(found: Item) -> List[str]:
    """The artifacts it touches, as they were when the words were read."""
    return list(_against(found))


def left(ctx: Context, found: Item, artifact: str) -> bool:
    """`artifact` is touched, and still is as it was when the words were read."""
    was = _against(found).get(artifact)
    return was is not None and ctx.work.version(artifact) == was


def unmoved(ctx: Context, found: Item) -> bool:
    """The agent is through with these words, and nothing the person approves changed for them: they are asked, for
    what they said would otherwise end with no word to them. What did change they see where they approve it."""
    against = _against(found)
    if not against or meaning(found) != CHANGE or any(left(ctx, found, a) and a not in as_is(found) for a in against):
        return False
    theirs = {o["artifact"] for s in ctx.contract.stage_ids() for o in ctx.contract.stage(s)["outputs"] if o.get("approval")}
    return bool(as_is(found)) and not any(a in theirs and not left(ctx, found, a) for a in against)


def _newer(ctx: Context, found: Item) -> List[Item]:
    """Newer words that ask for a change of all that these left as it is, and still stand: what becomes of them answers
    for both."""
    still = {a for a in _against(found) if left(ctx, found, a)}
    after = items(ctx)
    after = after[[i.id for i in after].index(found.id) + 1 :]
    return [i for i in after if meaning(i) == CHANGE and still <= set(_against(i)) and _said(ctx, i) != "reject"]


def earlier(ctx: Context, found: Item) -> List[Item]:
    """The older words that the person answers together with `found`."""
    return [i for i in items(ctx) if unmoved(ctx, i) and _said(ctx, i) is None and found.id in [n.id for n in _newer(ctx, i)]]


def _said(ctx: Context, found: Item) -> Optional[str]:
    said = word(ctx, found)
    return said.kind if said is not None else None


def _agreed(ctx: Context, found: Item) -> bool:
    """The person agreed that nothing changes for these words."""
    return any(unmoved(ctx, i) and _said(ctx, i) == "confirm" for i in [found, *_newer(ctx, found)])


def word(ctx: Context, found: Item) -> Optional[approvals.Record]:
    """The person's newest word on what the directive, as it is now, would do."""
    doc, newest = _doc(ctx), approvals.in_force(ctx.records, found.id, WORDS)
    return newest if doc is not None and newest is not None and newest.digest == doc.parts.get(found.id) else None


def status(ctx: Context, found: Item) -> str:
    """`new`: the agent has not said what it is. `ask`: the person has to agree, to what it undoes or to that nothing
    changes. `doing`: something it touches is not changed yet, nor saved again as it was. `done`: nothing is left."""
    kind = meaning(found)
    if kind == UNKNOWN:
        return NEW
    if kind not in (CHANGE, CANCEL):
        return DONE
    said = word(ctx, found)
    if said is not None and said.kind == "reject":
        return DONE
    if kind == CANCEL:
        return ASK if said is None else DONE
    same = as_is(found)
    if not any(left(ctx, found, a) and a not in same for a in _against(found)):
        return ASK if said is None and unmoved(ctx, found) and not _newer(ctx, found) else DONE
    # once the agent looked at a part of it, what it undoes was agreed to
    return ASK if said is None and not same and cost(ctx, on(found)).tasks else DOING


def ends(ctx: Context, found: Item) -> bool:
    """The person has to say whether these words end the work."""
    return meaning(found) == CANCEL and status(ctx, found) == ASK


def opened(ctx: Context) -> Optional[Item]:
    """The directive that comes next: words to end the work, unless newer ones may take them back; then the oldest
    nobody has read yet, for the same reason; then the oldest the person has to agree to; then the oldest that is
    being done."""
    found = [(status(ctx, i), i) for i in items(ctx)]
    for said, last in reversed(found):
        if said == NEW:
            break
        if said == ASK and meaning(last) == CANCEL:
            return last
    return next((i for wanted in (NEW, ASK, DOING) for said, i in found if said == wanted), None)


def doing(ctx: Context, artifacts: Sequence[str]) -> List[Tuple[Item, List[str]]]:
    """The changes that still have to reach one of `artifacts`, oldest first, with what of it they touch."""
    out = []
    for found in items(ctx):
        here = [a for a in artifacts if left(ctx, found, a) and a not in as_is(found)]
        if here and meaning(found) == CHANGE and status(ctx, found) == DOING:
            out.append((found, [o for o in on(found) if artifact_of(o) in here]))
    return out


def beside(ctx: Context, found: Item) -> List[Tuple[Item, List[str]]]:
    """The other changes that are open and touch what `found` touches, with that: two may go against each other."""
    out = []
    for other in items(ctx):
        both = [o for o in on(other) if o in on(found)]
        if both and other.id != found.id and meaning(other) == CHANGE and status(ctx, other) in (ASK, DOING):
            out.append((other, both))
    return out


def followed(ctx: Context, artifact: str) -> List[Item]:
    """The changes said of `artifact`, oldest first, without those the person took back, or agreed ask for nothing."""
    out = []
    for found in items(ctx):
        if meaning(found) != CHANGE or artifact not in _against(found):
            continue
        if _said(ctx, found) != "reject" and not (unmoved(ctx, found) and _agreed(ctx, found)):
            out.append(found)
    return out


def unapproved(ctx: Context, artifact: str) -> List[Item]:
    """The changes said of `artifact` since the person last approved a version of it."""
    newest = approvals.newest_at([r for r in ctx.records if r.kind == "approve"], artifact)
    said = [(found, approvals.moment(found.fields.get("At", ""))) for found in followed(ctx, artifact)]
    return [found for found, at in said if newest is None or at is None or at > newest]


def cited(found: Item) -> str:
    """The words on one line, for a reason; cut when they are long, for the file has them all."""
    flat = " ".join(words(found).split())
    return flat if len(flat) <= CITED else flat[:CITED].rstrip() + "…"


def paused(ctx: Context) -> Optional[str]:
    """What the person said when they let the work rest; None while it does not."""
    entry = ctx.state.other.get(PAUSED)
    return str(entry.get("words", "")) if isinstance(entry, dict) else None


def cancelled(ctx: Context) -> bool:
    """The person confirmed that the work ends here."""
    return ending(ctx) is not None


def asked(refs: Sequence[str]) -> bool:
    """The step that waits on the person is about their own words."""
    return any(r.startswith(PREFIX + "-") for r in refs)


def ending(ctx: Context) -> Optional[Item]:
    """The directive that cancelled the work."""
    for found in items(ctx):
        said = word(ctx, found) if meaning(found) == CANCEL else None
        if said is not None and said.kind == "confirm":
            return found
    return None


def readings(work: WorkDir) -> List[Item]:
    """The directives the agent has read, from the saved file alone: for the end of each of its turns."""
    text = work.read(FILE)
    found = parse(DIRECTIVES, text, FILE)[0].items if text is not None else []
    return [i for i in found if i.id.startswith(PREFIX + "-") and meaning(i) in MEANINGS]


def answerable(ctx: Context, ident: str, kind: str) -> Item:
    """The directive on which the person may say `confirm` or `reject` now; Refused with why not."""
    found = _known(ctx, ident)
    where, over = status(ctx, found), ending(ctx)
    if where == NEW:
        raise Refused("chưa ai đọc `%s`, nên chưa biết nó làm gì; agent gọi `aw next` để đọc" % ident)
    if where == ASK or kind == "reject" and (where == DOING or over is not None and over.id == ident):
        return found
    raise Refused("`%s` không chờ bạn %s gì" % (ident, "xác nhận" if kind == "confirm" else "từ chối"))


def how(ctx: Context, ident: str) -> str:
    """What the person types at a terminal about the directive that waits on them."""
    found = item(ctx, ident)
    if found is not None and unmoved(ctx, found):
        return "`aw confirm %s`, hay `aw reject %s <phải đổi gì>` để agent sửa" % (ident, ident)
    return "`aw confirm %s`, hay `aw reject %s <lý do>` để không làm theo" % (ident, ident)


def _known(ctx: Context, ident: str) -> Item:
    found = item(ctx, ident)
    if found is None:
        raise Refused("không có `%s`; đang có %s" % (shown(ident), ", ".join(i.id for i in items(ctx)) or "không chỉ đạo nào"))
    return found


# --- what it costs ------------------------------------------------------------------------------------


def artifact_of(ref: str) -> str:
    """The artifact an entry of `On` belongs to."""
    return ref if ref in ARTIFACTS else _ON[ref.split("-")[0]]


def _made_at(ctx: Context) -> Dict[str, int]:
    """artifact -> the place in the flow of the stage that makes it."""
    return {o["artifact"]: n for n, s in enumerate(ctx.contract.stage_ids()) for o in ctx.contract.stage(s)["outputs"]}


def _serving(ctx: Context, prefix: str, needs: Iterable[str]) -> Set[str]:
    """The items of the design with this prefix that serve one of `needs`."""
    doc = ctx.parsed(DESIGN_FILE).doc
    wanted = set(needs)
    return {i.id for i in doc.items if i.id.startswith(prefix) and wanted & set(split_list(i.fields.get("Serves", "")))} if doc is not None else set()


def _needs_of(ctx: Context, ident: str) -> Set[str]:
    doc = ctx.parsed(DESIGN_FILE).doc
    found = doc.item(ident) if doc is not None else None
    return set(split_list(found.fields.get("Serves", ""))) if found is not None else set()


def cost(ctx: Context, refs: Sequence[str]) -> Cost:
    """What a change to `refs` undoes. A finished task counts when it is touched itself, serves a need that is, or rests
    on a decision that is, or that serves such a need. Of a part of the design (`DES`) no task says that it rests on
    it: the tasks of the need it serves count."""
    places = _made_at(ctx)
    touched = {artifact_of(o) for o in refs}
    first = min((places[a] for a in touched), default=len(places))
    marks = [
        o["artifact"]
        for s in ctx.contract.stage_ids()[first:]
        for o in ctx.contract.stage(s)["outputs"]
        if o.get("approval") and approval_problem(ctx, o["artifact"]) is None
    ]
    finished = [t for t in tasks.items(ctx) if tasks.status(ctx, t.id) == tasks.DONE]
    if touched & set(refs):  # a whole artifact: nothing says which part, so every task rests on it
        return Cost(marks, [t.id for t in finished])
    needs = {o for o in refs if o.startswith("REQ-")}
    rests = needs | {o for o in refs if o.startswith("DEC-")} | _serving(ctx, "DEC-", needs)
    rests |= {n for o in refs if o.startswith("DES-") for n in _needs_of(ctx, o)}
    hit = []
    for task in finished:
        links = split_list(task.fields.get("Serves", "")) + split_list(task.fields.get("Based on", ""))
        if task.id in refs or rests & set(links):
            hit.append(task.id)
    return Cost(marks, hit)


# --- writing ------------------------------------------------------------------------------------------


def _save(work: WorkDir, text: str, message: str, ident: str, entry: Dict[str, Any]) -> None:
    doc, problems = parse(DIRECTIVES, text, FILE)
    written = doc.item(ident)
    if problems or written is None:
        raise Refused("không dựng được `%s`: %s" % (FILE, "; ".join(str(p) for p in problems) or "thiếu `%s`" % ident))
    kept = {**entry, "sha": digest(written.body)}

    def change(state: State) -> None:
        state.other[KEPT] = {**_kept(state), ident: kept}

    result = save_files(work, {FILE: text}, message, engine=True, change=change)
    if not result.ok:
        raise Refused("không ghi được: %s" % "; ".join(result.messages()))


def _block(ident: str, fields: Dict[str, str], body: str) -> str:
    return "## %s\n%s\n\n%s\n" % (ident, "\n".join("- %s: %s" % pair for pair in fields.items()), body)


def _readable(work: WorkDir) -> Context:
    ctx = build(work)
    if "approvals" in ctx.problems:
        raise Refused(ctx.problems["approvals"])
    parsed, saved = ctx.parsed(FILE), work.read(FILE)
    if (saved is None) != (FILE not in ctx.state.files) or saved is not None and digest(saved) != ctx.state.files.get(FILE):
        raise Refused("`%s` đã bị sửa hay xoá ngoài engine; khôi phục: `git checkout HEAD -- \"%s/%s\"`" % (FILE, work.rel, FILE))
    if parsed.error is not None and not parsed.missing:
        raise Refused(parsed.error)
    return ctx


def add(work: WorkDir, text: str) -> int:
    """Keep what the person said as the next `DIR-n`, not read yet; its number. Like a source they typed: letter for
    letter, personal data masked. Words that look like a secret are not kept at all and not repeated."""
    from aw import loop

    body = quoted(words_as_kept(work, text))
    ctx = _readable(work)
    numbers = [int(i.id.split("-")[1]) for i in items(ctx)]
    number = max([ctx.state.ids.get(PREFIX, 0), *numbers]) + 1
    ident = "%s-%d" % (PREFIX, number)
    fields = {"At": loop.now(), "Meaning": UNKNOWN, "On": NONE, "Against": NONE, "From": NONE}
    saved = work.read(FILE)
    head = "# Directives\n\n" if saved is None else saved.rstrip("\n") + "\n\n"
    _save(work, normalise_str(head + _block(ident, fields, body)), "aw: lời người duyệt, %s" % ident, ident, {})
    return number


def words_as_kept(work: WorkDir, text: str) -> str:
    """`text` with personal data masked; Refused when it is empty or looks like a secret."""
    said = normalise_str(text).strip("\n")
    if not said.strip():
        raise Refused("lời rỗng; chưa ghi gì")
    if scan_secrets(said):
        raise Refused("lời giống một secret nên không ghi (không in lại); bỏ nó ra rồi gõ lại")
    enabled, patterns = masking(work)
    try:
        return mask_pii(said, patterns, enabled)
    except ValueError as e:
        raise Refused("chưa ghi gì: %s" % e) from None


def pause(work: WorkDir, said: str) -> None:
    """Let the work rest: no step is handed out until `resume`. Nothing else changes, no version and no approval."""
    from aw import loop

    entry = {"at": loop.now(), "words": " ".join(words_as_kept(work, said).split())}
    result = save_state(work, lambda state: state.other.__setitem__(PAUSED, entry), "aw: người cho việc tạm dừng")
    if not result.ok:
        raise Refused("không ghi được: %s" % "; ".join(result.messages()))


def resume(work: WorkDir) -> bool:
    """Let the work go on; False when it was not resting."""
    if PAUSED not in work.state().other:
        return False
    result = save_state(work, lambda state: state.other.pop(PAUSED, None), "aw: người cho việc chạy tiếp")
    if not result.ok:
        raise Refused("không ghi được: %s" % "; ".join(result.messages()))
    return True


def _checked_on(ctx: Context, refs: Sequence[str]) -> List[str]:
    """`refs` without repeats, each entry there now."""
    out = list(dict.fromkeys(o.strip().strip("`") for o in refs if o.strip()))
    for entry in out:
        if entry not in ARTIFACTS and not _ITEM.fullmatch(entry):
            raise Refused("`%s` không phải mục mà một lời đổi ý đụng được; nhận: %s" % (shown(entry), _FORM))
        artifact = artifact_of(entry)
        if ctx.work.version(artifact) is None:
            raise Refused("việc này chưa có `%s`, nên không có `%s`" % (artifact, entry))
        doc = ctx.parsed(_FILES[artifact]).doc if entry not in ARTIFACTS else None
        if doc is not None and doc.item(entry) is None:
            raise Refused("`%s` không có mục `%s`" % (_FILES[artifact], entry))
    return out


def _checked_objection(kind: str, objection: str) -> str:
    said = objection.strip()
    if not said:
        return ""
    if kind not in (CHANGE, CANCEL):
        raise Refused("`--but` chỉ đi cùng `%s` hay `%s`: nó là lời phản biện của agent về điều người muốn làm" % (CHANGE, CANCEL))
    if "\n" in said or "\r" in said:
        raise Refused("lời phản biện phải là một dòng")
    if len(said) > OBJECTION_LIMIT:
        raise Refused("lời phản biện tối đa %d ký tự" % OBJECTION_LIMIT)
    if scan_secrets(said):
        raise Refused("lời phản biện giống một secret nên không ghi")
    return said


def perform(work: WorkDir, console: Console, ident: str, kind: str, refs: Sequence[str], objection: str) -> str:
    """`aw directive`: `classify`, and what the engine can do at once for such words. That comes first: words not
    classified yet are read again, words classified and not followed are lost."""
    from aw import loop
    from aw.work import record_person_source

    ctx, found, _ = _reading(work, ident, kind, refs, objection)
    if loop.is_merged(ctx):
        raise Refused("việc này đã merge: lời này không đổi được gì ở đây. Bảo người mở việc mới ở checkout chính")
    number = 0
    if kind == SOURCE:
        number = record_person_source(work, console, words(found))
    elif kind == PAUSE:
        pause(work, words(found))
    said = classify(work, ident, kind, refs, objection, {"source": number} if number else {})
    if kind == SOURCE:
        return "%s. Lời đó nay là nguồn %d; phạm vi chờ người duyệt lại. Gọi `aw next`" % (said, number)
    if kind == PAUSE:
        return "%s. Việc tạm dừng tới khi người gõ `/aw tiếp`; dừng ở đây" % said
    if kind == QUESTION:
        return "%s: không đổi gì ở việc này. Trả lời người ở cuối lượt, rồi gọi `aw next`" % said
    if kind == NEW_WORK:
        return "%s: không đổi gì ở việc này. Bảo người mở việc mới ở checkout chính bằng `/aw-start`, rồi gọi `aw next`" % said
    ctx = build(work)
    after = item(ctx, ident)
    if after is None or status(ctx, after) != ASK:
        return said + ". Gọi `aw next`: engine giao phần phải sửa"
    why = "xác nhận huỷ" if kind == CANCEL else "đồng ý làm lại task đã xong: %s" % ", ".join(cost(ctx, on(after)).tasks)
    return "%s; chờ người %s. Gọi `aw next`" % (said, why)


def classify(work: WorkDir, ident: str, kind: str, refs: Sequence[str], objection: str, more: Optional[Dict[str, Any]] = None) -> str:
    """Keep what the agent takes the words of `ident` for, and what they touch. Once: only the person has it read
    again, by saying it anew. `more`: what else is kept of it."""
    ctx, found, fields = _reading(work, ident, kind, refs, objection)
    _rewrite(work, ctx, found, fields, found.body, "aw: %s là %s" % (ident, kind), more or {})
    return "`%s`: %s%s" % (ident, kind, ", đụng %s" % fields["On"] if fields["On"] != NONE else "")


def _reading(work: WorkDir, ident: str, kind: str, refs: Sequence[str], objection: str) -> Tuple[Context, Item, Dict[str, str]]:
    """The directive and its fields once it is read as `kind`; Refused when it cannot be."""
    ctx = _readable(work)
    found = _known(ctx, ident)
    if meaning(found) != UNKNOWN:
        raise Refused("`%s` đã xếp loại là `%s`; chỉ người nói lại (`/aw %s <lời>`) mới xếp lại được" % (ident, found.fields["Meaning"], ident))
    if kind not in MEANINGS:
        raise Refused("loại phải là một trong %s" % ", ".join("`%s`" % m for m in MEANINGS))
    if kind == CHANGE and not [o for o in refs if o.strip()]:
        raise Refused("`%s` cần `--on <mục,…>`: lời này đụng mục nào; nhận: %s" % (CHANGE, _FORM))
    if kind != CHANGE and [o for o in refs if o.strip()]:
        raise Refused("`--on` chỉ đi cùng `%s`" % CHANGE)
    touched = _checked_on(ctx, refs)
    said = _checked_objection(kind, objection)
    entry = _entry(ctx, ident)
    if _as_read(kind, touched) in entry.get("not", []):
        raise Refused("người đã nói lại `%s` vì đọc như vậy là không đúng ý họ; đọc cả lời ở `%s`, rồi chọn cách hiểu khác" % (ident, FILE))
    if said and entry.get("objected"):
        raise Refused("đã phản biện một lần về `%s`; người đã nghe và nói lại, nên làm theo, bỏ `--but`" % ident)
    against = ["%s@%s" % (a, work.version(a)) for a in dict.fromkeys(artifact_of(o) for o in touched)]
    fields = {
        **found.fields,
        "Meaning": kind,
        "On": ", ".join(touched) or NONE,
        "Against": ", ".join(against) or NONE,
        "From": work.git.head("HEAD") or NONE,
        **({"Objection": said} if said else {}),
    }
    return ctx, found, fields


def keep_as_is(work: WorkDir, artifact: str) -> List[str]:
    """The agent saved `artifact` again as it was while changes still had to reach it: it finds nothing to change there.
    Kept with each of them, so that the loop goes on; which ones. The person is asked, or told (`unmoved`)."""
    out = []
    for found, _ in doing(_readable(work), [artifact]):
        fields = {**found.fields, "Unchanged": ", ".join([*as_is(found), artifact])}
        _rewrite(work, _readable(work), found, fields, found.body, "aw: giữ nguyên %s sau khi xét %s" % (artifact, found.id), {})
        out.append(found.id)
    return out


def _entry(ctx: Context, ident: str) -> Dict[str, Any]:
    entry = _kept(ctx.state).get(ident)
    return dict(entry) if isinstance(entry, dict) else {}


def _as_read(kind: str, touched: Sequence[str]) -> str:
    """One way to read a directive: what it is, with what it touches."""
    return " ".join([kind, *sorted(touched)])


def say_again(work: WorkDir, ident: str, text: str) -> Tuple[str, int]:
    """The person says what they meant by `ident`: their words are added to it, and it is read again, not as it was.
    (what it may not be taken for any more or "", the source it became or 0). Said of a change of which the agent
    left everything as it is, it was read right: only what came of it was not."""
    from aw import loop

    ctx = _readable(work)
    found, body = _known(ctx, ident), quoted(words_as_kept(work, text))
    before, where, said = meaning(found), status(ctx, found), word(ctx, found)
    if before == CANCEL and said is not None and said.kind == "confirm":
        raise Refused("việc này đã huỷ theo %s; muốn làm tiếp thì gõ /aw tiếp" % ident)
    right = where == ASK and unmoved(ctx, found)
    if before in (CHANGE, CANCEL) and where == DONE:
        why = "đã sửa xong theo %s rồi" if said is None or said.kind != "reject" else "bạn đã rút %s rồi"
        raise Refused((why + ". Muốn đổi nữa thì gõ: /aw <lời>") % ident)
    if before == PAUSE:
        resume(work)  # it rests because these words were taken for that
    entry = _entry(ctx, ident)
    wrong = [*entry.get("not", []), *([_as_read(before, on(found))] if before != UNKNOWN and not right else [])]
    more = {"not": list(dict.fromkeys(wrong)), **({"objected": True} if found.fields.get("Objection") else {})}
    fields = {"At": loop.now(), "Meaning": UNKNOWN, "On": NONE, "Against": NONE, "From": NONE}
    _rewrite(work, ctx, found, fields, "%s\n>\n%s" % (found.body, body), "aw: người nói lại %s" % ident, more)
    number = entry.get("source") if before == SOURCE else None
    return "" if right else before, number if isinstance(number, int) else 0


def _rewrite(work: WorkDir, ctx: Context, found: Item, fields: Dict[str, str], body: str, message: str, more: Dict[str, Any]) -> None:
    doc = _doc(ctx)
    assert doc is not None
    blocks = [_block(i.id, *((fields, body) if i.id == found.id else (i.fields, i.body))) for i in doc.items]
    _save(work, normalise_str("# Directives\n\n" + "\n".join(blocks)), message, found.id, {**_entry(ctx, found.id), **more})
