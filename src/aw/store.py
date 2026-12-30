"""The one save path of a work (spec SP3a §5.8, SP3b §5.8, INV-015).

check the format and the item ids → keep the human fields as recorded → scan for secrets → write every
file through a temporary file and `os.replace` → update `state.json` → commit exactly those files →
delete the drafts. A step that fails leaves the work directory, the index and the drafts as they were,
so the same save can simply be run again.
"""

from __future__ import annotations

import json
import os
import re
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any, Callable, Dict, Iterator, List, Mapping, Optional, Sequence, Set, Tuple

from aw import approvals, decisions
from aw.console import Refused
from aw.formats import COMMENTS, DESIGN, DIRECTIVES, OPEN_QUESTIONS, REVIEW, SAVEABLE, SOURCE, WORK_ITEM, review_number, source_path, spec_for
from aw.formats.read import HEAD, Doc, Problem, parse, render, visible
from aw.formats.review import MACHINE, MACHINE_TABLES
from aw.formats.schema import FieldSpec, FileSpec
from aw.formats.work_item import MAX_SOURCE_NUMBER, SOURCE_COLUMNS, SOURCE_NUMBER
from aw.git import Git, GitError
from aw.markdown import lex_blocks
from aw.secrets import SecretHit, mask_pii, scan_secrets
from aw.state import FILE as STATE_FILE
from aw.state import State, StateError, dumps, write_atomic
from aw.text import digest, normalise, normalise_str, set_digest

ROOT = "docs/aw"
DRAFTS = ".aw/draft"
APPROVALS_FILE = "approvals.json"
WORK_ITEM_FILE = "work-item.md"
BASE_FILE = "evidence/base.json"  # the starting points the machine moved the work to (`aw.moves`, spec SP17)
# not covered by the digests of `state.json`: it holds them, and approvals are appended by their own command
UNTRACKED = (STATE_FILE, APPROVALS_FILE)

REDACTED_SECRET = "[redacted: secret]"
NOTICE_PREFIX = "NOTICE"
NOTICE_TEXT = "Đoạn này có secret nên máy đã bỏ cả đoạn. Hãy cân nhắc đổi secret đó, vì nó đã nằm trong nguồn gốc."

Masking = Tuple[bool, Sequence[str]]

_SOURCE_FILE = re.compile(r"sources/([1-9][0-9]*)\.md")
_ROW_NUMBER = re.compile(SOURCE_NUMBER)
_KINDS = ("ticket", "document", "person", "operate")  # spec SP3a §5.4
_PERSON = "person"
# the cells of a person's row after its number: Kind, Ref, Trust, Replaces
_PERSON_CELLS = (_PERSON, "none", "trusted", "none")
_TMP_SUFFIX = ".aw-tmp"


@dataclass
class SaveResult:
    ok: bool
    problems: List[Problem]
    # (path in the work directory, hit)
    secrets: List[Tuple[str, SecretHit]]
    commit: Optional[str] = None  # None when nothing changed

    def messages(self) -> List[str]:
        """One line per problem and per secret found; never a secret's value."""
        lines = [str(p) for p in self.problems]
        lines += ["%s:%d: có secret (%s); bỏ nó ra rồi lưu lại" % (path, hit.line, hit.kind) for path, hit in self.secrets]
        return lines


class WorkDir:
    """The directory of one work: `docs/aw/<name>` in the worktree, drafts in `.aw/draft/<name>`."""

    def __init__(self, git: Git, name: str) -> None:
        self.git = git
        self.name = name
        self.rel = ROOT + "/" + name  # for git, with `/`
        self.path = git.root.joinpath(*ROOT.split("/"), name)
        self.draft = git.root.joinpath(*DRAFTS.split("/"), name)
        self._frozen: Optional[Dict[str, str]] = None  # set only inside `frozen()`

    @contextmanager
    def frozen(self) -> Iterator[None]:
        """Read the saved files once for a block that writes nothing (the peek of the Stop hook, SP10a):
        every `texts()` inside the block gives that one read. Nested blocks share it."""
        if self._frozen is not None:
            yield
            return
        self._frozen = self.texts()
        try:
            yield
        finally:
            self._frozen = None

    def read(self, rel: str) -> Optional[str]:
        """A saved file of the work, normalised; None if there is none."""
        try:
            raw = (self.path / rel).read_bytes()
        except (FileNotFoundError, IsADirectoryError, NotADirectoryError):
            return None
        return normalise_str(raw.decode("utf-8", "replace"))

    def texts(self) -> Dict[str, str]:
        """Every saved file of the work but `state.json` and `approvals.json`, by path."""
        if self._frozen is not None:
            return dict(self._frozen)
        out: Dict[str, str] = {}
        if not self.path.is_dir():
            return out
        for path in sorted(self.path.rglob("*")):
            rel = path.relative_to(self.path).as_posix()
            if path.is_file() and rel not in UNTRACKED:
                out[rel] = self.read(rel) or ""
        return out

    def version(self, artifact: str) -> Optional[str]:
        """The version of an artifact as saved now (spec SP3a §5.2); None while it has no file."""
        return _version(self.texts(), artifact)

    def state(self) -> State:
        return State.load(self.path)


# --- versions and parts ----------------------------------------------------------------------------


SIGNALS_ARTIFACT = "signals"  # `evidence/signals.json`: versioned like an artifact so that a judgement can name it (SP4d3)


def artifact_of(rel: str) -> Optional[str]:
    if rel == WORK_ITEM_FILE or _SOURCE_FILE.fullmatch(rel):
        return WORK_ITEM.kind
    if rel == "evidence/signals.json":
        return SIGNALS_ARTIFACT
    spec = spec_for(rel)
    return spec.kind if spec is not None and spec is not SOURCE else None


def _files_of(texts: Mapping[str, str], artifact: str) -> Dict[str, str]:
    """The files that are `artifact` now; of the review reports, only that of the last round."""
    found = {rel: text for rel, text in texts.items() if artifact_of(rel) == artifact}
    if artifact == REVIEW.kind and found:
        last = max(found, key=lambda rel: review_number(rel) or 0)
        return {last: found[last]}
    return found


def _as_confirmed(texts: Mapping[str, str], item: str) -> str:
    """The work item `item` with the `Base` the person confirmed in place of the one the machine moved it to: the move
    makes no new version (`CAP-plan-03`, spec SP17). Any other `Base` is somebody's edit, and counts as one."""
    try:
        found = json.loads(texts.get(BASE_FILE, "null"))
    except ValueError:
        return item
    if not isinstance(found, dict) or not found.get("now") or not found.get("confirmed"):
        return item
    head, mark, rest = item.partition("\n## ")
    moved, confirmed = "\n- Base: %s\n" % found["now"], "\n- Base: %s\n" % found["confirmed"]
    return (head + "\n").replace(moved, confirmed, 1)[:-1] + mark + rest


def _version(texts: Mapping[str, str], artifact: str) -> Optional[str]:
    files = _files_of(texts, artifact)
    if artifact == WORK_ITEM.kind:
        if WORK_ITEM_FILE not in files:
            return None
        files[WORK_ITEM_FILE] = _as_confirmed(texts, files[WORK_ITEM_FILE])
        return set_digest({rel: digest(text) for rel, text in files.items()})
    if len(files) != 1:
        return None
    return digest(next(iter(files.values())))


def _parts(texts: Mapping[str, str], artifact: str) -> Dict[str, str]:
    """The parts of an artifact, by key; a source of the work item is one part, keyed by its path."""
    files = _files_of(texts, artifact)
    parts: Dict[str, str] = {}
    for rel, text in sorted(files.items()):
        if _SOURCE_FILE.fullmatch(rel):
            parts[rel] = digest(text)
            continue
        spec = spec_for(rel)
        if spec is not None:
            parts.update(parse(spec, text, rel)[0].parts)
    return parts


# --- checks ahead of a write -----------------------------------------------------------------------


def _safe(rel: str) -> bool:
    """A plain path inside the work directory, with `/`."""
    if not rel or "\\" in rel or ":" in rel or rel.startswith("/"):
        return False
    if PurePosixPath(rel).as_posix() != rel:  # `./a`, `a//b`, `a/./b` name another spelling of a path
        return False
    parts = PurePosixPath(rel).parts
    return all(p not in ("", ".", "..") for p in parts) and not rel.endswith(_TMP_SUFFIX)


def _number(item_id: str, prefix: str) -> Optional[int]:
    head = prefix + "-"
    if item_id.startswith(head) and item_id[len(head) :].isdigit():
        return int(item_id[len(head) :])
    return None


def _check_ids(
    doc: Doc, previous: Optional[Doc], state: State, rel: str, carried: Mapping[str, Set[int]] = {}
) -> List[Problem]:
    """New ids continue the counter: an id once given and then deleted is never given again.

    `carried`: ids of earlier rounds of review, which a later report copies."""
    problems: List[Problem] = []
    for item_spec in doc.spec.items:
        if not item_spec.counted:
            continue
        prefix = item_spec.prefix
        before: Set[int] = set()
        if previous is not None:
            before = {n for n in (_number(i.id, prefix) for i in previous.items) if n is not None}
        counter = max([state.ids.get(prefix, 0)] + list(before))
        before |= carried.get(prefix, set())
        expected = counter + 1
        found = sorted((n, item.line) for n, item in ((_number(i.id, prefix), i) for i in doc.items) if n is not None)
        for number, line in found:
            if number in before:
                continue
            if number == expected:
                expected += 1
            elif number <= counter:
                problems.append(
                    Problem(
                        rel,
                        line,
                        "mã `%s-%d` đã được cấp rồi bị xoá, không dùng lại được; mã mới kế tiếp là `%s-%d`"
                        % (prefix, number, prefix, expected),
                    )
                )
            else:
                problems.append(
                    Problem(rel, line, "mã mới phải tăng liên tục: cần `%s-%d` ở đây" % (prefix, expected))
                )
    return problems


def _record_ids(doc: Doc, state: State) -> None:
    for item_spec in doc.spec.items:
        if not item_spec.counted:
            continue
        numbers = [n for n in (_number(i.id, item_spec.prefix) for i in doc.items) if n is not None]
        if numbers:
            state.ids[item_spec.prefix] = max([state.ids.get(item_spec.prefix, 0)] + numbers)


def _check_human(doc: Doc, human_values: Mapping[str, str], rel: str) -> List[Problem]:
    """A field only a person writes (†) holds the value of its record, or its default when there is none."""
    problems: List[Problem] = []

    def check(key: str, specs: Sequence[FieldSpec], values: Mapping[str, str], lines: Mapping[str, int], line: int) -> None:
        for spec in specs:
            if not spec.human or spec.name not in values:
                continue  # a missing field is a format problem
            recorded = human_values.get("%s.%s" % (key, spec.name))
            expected = recorded if recorded is not None else spec.default
            if values[spec.name] == expected:
                continue
            if recorded is None:
                said = "chưa có bản ghi của người nên phải để `%s`" % spec.default
            else:
                said = "phải giữ đúng giá trị người đã ghi"
            problems.append(
                Problem(
                    rel,
                    lines.get(spec.name, line),
                    "trường `%s` của `%s` chỉ người ghi, bằng lệnh `aw`; %s" % (spec.name, key, said),
                )
            )

    check(HEAD, doc.spec.head, doc.head, doc.head_lines, 1)
    for item in doc.items:
        item_spec = next((s for s in doc.spec.items if _number(item.id, s.prefix) is not None), None)
        if item_spec is not None:
            check(item.id, item_spec.fields, item.fields, item.field_lines, item.line)
    for section_spec in doc.spec.sections:
        section = doc.sections.get(section_spec.name)
        if section is not None:
            check(section.id, section_spec.fields, section.fields, section.field_lines, section.line)
    return problems + _deleted_human(doc, human_values, rel)


def _deleted_human(doc: Doc, human_values: Mapping[str, str], rel: str) -> List[Problem]:
    """An item that holds what a person wrote (an answer, `Durable: yes`, a resolution) is not deleted:
    only a person takes their word back."""
    present = {i.id for i in doc.items}
    problems: List[Problem] = []
    for key, value in sorted(human_values.items()):
        owner, _, name = key.rpartition(".")
        if owner in present:
            continue
        for item_spec in doc.spec.items:
            spec = next((f for f in item_spec.fields if f.human and f.name == name), None)
            if spec is None or _number(owner, item_spec.prefix) is None or value == spec.default:
                continue
            problems.append(
                Problem(
                    rel,
                    1,
                    "`%s` giữ `%s` do người ghi bằng lệnh `aw`; không xoá được mục này, chỉ người rút lời mình"
                    % (owner, name),
                )
            )
    return problems


def _check_high(doc: Doc, records: Sequence[approvals.Record], rel: str) -> List[Problem]:
    """In a `high` job a decision says what the person chose, or nothing (spec SP4b1 §5.3).

    Without a record of a choice: `Chosen: none`, no `### Reason`, no `### Critique`. With one, while
    the decision is as it was put to the person: their letter and reason. Once it is not: all three out.
    """
    problems: List[Problem] = []
    for item in doc.items:
        if _number(item.id, "DEC") is None:
            continue
        found = approvals.in_force(records, item.id + decisions.CHOICE, ("set",))
        values = found.extra.get("values") if found is not None else None
        stands = found is not None and found.extra.get("body") == decisions.body_digest(doc, item.id)
        chosen = item.fields.get("Chosen", "")
        reason = item.subsections.get("Reason")
        said: Optional[str] = None
        if stands and isinstance(values, dict):
            letter = values.get(item.id + ".Chosen")
            why = values.get(item.id + ".Reason")
            if chosen != letter or reason is None or normalise_str(reason).strip() != normalise_str(str(why)).strip():
                said = "người đã chọn ở `%s`; giữ đúng `Chosen` và `### Reason` người đã ghi" % item.id
        elif chosen != "none" or reason is not None or "Critique" in item.subsections:
            if found is None:
                said = (
                    "`%s` chỉ người chọn (`aw choose %s`): để `Chosen: none`, chưa có `### Reason` và `### Critique`"
                    % (item.id, item.id)
                )
            else:
                said = (
                    "`%s` đã đổi sau khi người chọn: đặt lại `Chosen: none`, bỏ `### Reason` và `### Critique`; "
                    "người chọn lại" % item.id
                )
        if said is not None:
            problems.append(Problem(rel, item.field_lines.get("Chosen", item.line), said))
    return problems


def _machine_items(doc: Optional[Doc]) -> Dict[str, Tuple[Any, ...]]:
    if doc is None:
        return {}
    prefixes = [s.prefix for s in doc.spec.items if s.machine]
    return {
        i.id: (i.title, tuple(i.fields.items()), i.body, i.line)
        for i in doc.items
        if any(_number(i.id, prefix) is not None for prefix in prefixes)
    }


def _review_kept(work: WorkDir, doc: Doc, rel: str) -> List[Problem]:
    """The rows an agent's report says it kept are those the engine listed for the round (`CAP-verify-18`)."""
    number = review_number(rel)
    if number is None:
        return []
    from aw import keep

    try:
        found = json.loads(work.read("evidence/review.json") or "{}")
        listed = keep.from_entry(found.get("rounds", {}).get(str(number), {}).get("kept", []))
    except (ValueError, KeyError, TypeError, AttributeError):
        return [Problem(rel, 0, "không đọc được danh sách được giữ ở `evidence/review.json`")]
    return keep.check(doc, listed, rel)


def _carried_ids(work: WorkDir, rel: str) -> Dict[str, Set[int]]:
    """The `FIND` ids of the reports of the rounds before `rel`; empty for any other file."""
    number = review_number(rel)
    if number is None:
        return {}
    found: Set[int] = set()
    for other, text in work.texts().items():
        earlier = review_number(other)
        if earlier is not None and earlier < number:
            ids = (_number(i.id, "FIND") for i in parse(REVIEW, text, other)[0].items)
            found.update(n for n in ids if n is not None)
    return {"FIND": found}


def _but_choice(item: Optional[Tuple[Any, ...]]) -> Optional[Tuple[Any, ...]]:
    """A finding without `Choice`, which is the person's: `_check_human` holds it."""
    if item is None:
        return None
    return item[0], tuple(f for f in item[1] if f[0] != "Choice"), item[2]


def _review_machine(doc: Doc, previous: Optional[Doc], rel: str) -> List[Problem]:
    """In a report, the machine findings and the tables of `MACHINE_TABLES` stay exactly as saved."""
    if doc.spec is not REVIEW:
        return []

    def machine(of: Optional[Doc]) -> Dict[str, Tuple[Any, ...]]:
        if of is None:
            return {}
        return {i.id: (i.title, tuple(i.fields.items()), i.body) for i in of.items if i.fields.get("By") == MACHINE}

    def rows(of: Optional[Doc], name: str) -> List[Tuple[str, ...]]:
        return [] if of is None else [tuple(r.values()) for r in of.tables.get(name, ())]

    now, before = machine(doc), machine(previous)
    problems = []
    for id in sorted(set(now) | set(before)):
        if _but_choice(now.get(id)) != _but_choice(before.get(id)):
            problems.append(Problem(rel, 1, "`%s` chỉ máy ghi: phải giữ đúng như bản đã lưu, không thêm, xoá hay sửa" % id))
    for name in MACHINE_TABLES:
        if rows(doc, name) != rows(previous, name):
            problems.append(Problem(rel, 1, "bảng `%s` chỉ máy ghi: phải giữ đúng như bản đã lưu" % name))
    return problems


def _check_machine(doc: Doc, previous: Optional[Doc], rel: str) -> List[Problem]:
    """Items only the engine writes (`NOTICE-n`) stay exactly as saved: none added, removed or changed."""
    now, before = _machine_items(doc), _machine_items(previous)
    problems = []
    for id in sorted(set(now) | set(before)):
        if now.get(id, ())[:3] != before.get(id, ())[:3]:
            line = now[id][3] if id in now else 1
            problems.append(
                Problem(rel, line, "`%s` chỉ máy ghi: phải giữ đúng như bản đã lưu, không thêm, xoá hay sửa" % id)
            )
    return problems


def _comments_kept(doc: Doc, previous: Optional[Doc], rel: str) -> List[Problem]:
    """In `comments.md` the agent adds and removes no `CMT-n` and leaves the verbatim text as the engine wrote it."""
    if doc.spec is not COMMENTS:
        return []
    now = {i.id: i.body for i in doc.items}
    before = {i.id: i.body for i in previous.items} if previous is not None else {}
    out = [
        Problem(rel, 1, "`%s` chỉ máy ghi: nguyên văn góp ý phải giữ đúng như bản đã lưu, không thêm, xoá hay sửa mục" % id)
        for id in sorted(set(now) | set(before))
        if now.get(id) != before.get(id)
    ]
    if previous is not None:  # once the person decided, the kind they decided on stays
        for item in doc.items:
            old = previous.item(item.id)
            if old is not None and old.fields.get("Decision", "none") != "none" and old.fields.get("Proposed") != item.fields.get("Proposed"):
                out.append(Problem(rel, 1, "`%s` người đã quyết nên `Proposed` giữ như cũ" % item.id))
    return out


def _level_word(value: str) -> str:
    return re.split(r"[\s,;:]", value.strip(), maxsplit=1)[0]


def _kept_blocking(doc: Doc, previous: Optional[Doc], rel: str) -> List[Problem]:
    """D-094: a question saved as `blocking` stays, at `blocking`: `open-questions` has no approval,
    so lowering it would skip the person's answer. Read by its first word, so that nothing that may
    have been `blocking` slips through."""
    if previous is None or doc.spec.kind != OPEN_QUESTIONS.kind:
        return []
    problems = []
    for before in previous.items:
        if _level_word(before.fields.get("Level", "")) != "blocking":
            continue
        now = doc.item(before.id)
        if now is None:
            problems.append(Problem(rel, 1, "`%s` đã lưu ở mức `blocking`: không xoá được, người phải trả lời nó" % before.id))
        elif _level_word(now.fields.get("Level", "")) != "blocking":
            problems.append(
                Problem(rel, now.field_lines.get("Level", now.line), "`%s` đã lưu ở mức `blocking`: không hạ mức được" % before.id)
            )
    return problems


def _recorded_text(work: WorkDir, state: State, rel: str) -> Tuple[Optional[str], List[Problem]]:
    """The saved file as `state.json` records it: the baseline new ids, engine items and `blocking`
    questions are checked against. None when it was never saved.

    The working copy when its digest is the recorded one; else the copy committed at HEAD when that one
    is. A hand edit is no baseline (it would let a save bless it), but saving it again is how a person
    keeps a hand edit (spec SP3a §5.8), so it is not refused as such.
    """
    recorded = state.files.get(rel)
    if recorded is None:
        return None, []
    now = work.read(rel)
    if now is not None and digest(now) == recorded:
        return now, []
    path = work.rel + "/" + rel
    try:
        raw = work.git.show("HEAD", path)
        committed = normalise(raw) if raw is not None else None
    except (GitError, UnicodeDecodeError):
        committed = None
    if committed is not None and digest(committed) == recorded:
        return committed, []
    return None, [
        Problem(
            rel,
            0,
            "bản đã lưu bị sửa hay xoá ngoài `aw save`, và commit HEAD không có bản khớp state.json; "
            "khôi phục bằng `git checkout HEAD -- \"%s\"` (cả state.json nếu nó cũng bị sửa) rồi lưu lại" % path,
        )
    ]


def _saved_doc(work: WorkDir, state: State, rel: str, spec: FileSpec) -> Tuple[Optional[Doc], List[Problem]]:
    saved, problems = _recorded_text(work, state, rel)
    return (parse(spec, saved, rel)[0] if saved is not None else None), problems


def _prepare(
    work: WorkDir, state: State, rel: str, spec: FileSpec, text: str, human_values: Mapping[str, str]
) -> Tuple[Doc, List[Problem]]:
    doc, problems = parse(spec, text, rel)
    previous, unsure = _saved_doc(work, state, rel, spec)
    if unsure:
        return doc, unsure
    problems += _check_ids(doc, previous, state, rel, _carried_ids(work, rel))
    problems += _check_human(doc, human_values, rel)
    return doc, sorted(problems, key=lambda p: p.line)


def _written_by_the_person(state: State, numbers: Sequence[int]) -> List[Problem]:
    return [
        Problem(source_path(n), 0, "nguồn %d là lời người gõ bằng `aw source add`; không ghi lại được" % n)
        for n in numbers
        if str(n) in state.person_sources
    ]


def _check_person(work: WorkDir, state: State, doc: Doc, adding: Optional[int]) -> List[Problem]:
    """A person's words stay the person's (spec SP3a §5.4), in whatever way a work item is saved.

    A row says `person` only for a source recorded by `aw source add` (`adding`: the one being recorded
    now); each recorded source keeps its file as recorded and exactly one row `person`, `none`,
    `trusted`, `none`. Only the person supersedes their words: `Replaces` of any other row is `none` or
    one number that is not a recorded one. Kinds are a closed set and numbers have one spelling, so that
    no row can pass for either.
    """
    rel = WORK_ITEM_FILE
    recorded = set(state.person_sources) | ({str(adding)} if adding is not None else set())
    problems: List[Problem] = []
    rows: Dict[str, Tuple[str, ...]] = {}
    for row in doc.tables.get("Sources", []):
        number, *cells = (row.get(column, "") for column in SOURCE_COLUMNS)
        if not _ROW_NUMBER.fullmatch(number) or number in rows:
            problems.append(Problem(rel, 0, "cột `Source` phải là số nguyên từ 1, viết trơn, không trùng"))
            continue
        rows[number] = tuple(cells)
        replaces = cells[3]
        if number not in recorded and replaces != "none":
            if not _ROW_NUMBER.fullmatch(replaces):
                problems.append(Problem(rel, 0, "`Replaces` của nguồn %s phải là `none` hay một số nguồn viết trơn" % number))
            elif replaces in recorded:
                problems.append(
                    Problem(rel, 0, "`Replaces` của nguồn %s trỏ vào lời người gõ; chỉ người thay được lời mình" % number)
                )
        if cells[0] not in _KINDS:
            known = ", ".join("`%s`" % kind for kind in _KINDS)
            problems.append(Problem(rel, 0, "`Kind` của nguồn %s phải là một trong %s" % (number, known)))
        elif cells[0] == _PERSON and number not in recorded:
            problems.append(
                Problem(rel, 0, "nguồn %s ghi `person` nhưng không do người gõ; chỉ `aw source add` tạo được" % number)
            )
    for number in sorted(recorded, key=int):
        if rows.get(number) != _PERSON_CELLS:
            problems.append(
                Problem(rel, 0, "phải giữ dòng `| %s | person | none | trusted | none |` của lời người gõ" % number)
            )
    for number, recorded_digest in sorted(state.person_sources.items()):
        saved = work.read(source_path(int(number)))
        if saved is None or digest(saved) != recorded_digest:
            problems.append(Problem(source_path(int(number)), 0, "lời người gõ đã bị sửa hay xoá; khôi phục nó trước"))
    return problems


# --- writing ---------------------------------------------------------------------------------------


def _tmp(path: Path) -> Path:
    return path.with_name("." + path.name + _TMP_SUFFIX)


def _missing_dirs(paths: Sequence[Path], stop: Path) -> List[Path]:
    """Directories the writes will create, deepest first."""
    missing: Set[Path] = set()
    for path in paths:
        d = path.parent
        while d != stop and stop in d.parents and not d.exists():
            missing.add(d)
            d = d.parent
    return sorted(missing, key=lambda d: len(d.parts), reverse=True)


def _restore(backups: Sequence[Tuple[Path, Optional[bytes]]], leftovers: Sequence[Path], made: Sequence[Path]) -> None:
    """Put every file back as it was; best effort, nothing raised."""
    for path, old in reversed(backups):
        try:
            if old is None:
                path.unlink()
            else:
                path.write_bytes(old)
        except OSError:
            pass
    for tmp in leftovers:
        try:
            tmp.unlink()
        except OSError:
            pass
    for d in made:
        try:
            d.rmdir()
        except OSError:
            pass


def _write_and_commit(
    work: WorkDir, writes: Mapping[str, str], message: str, gone: Sequence[str] = ()
) -> Tuple[Optional[str], Optional[str]]:
    """Write `writes` (path in the work directory -> text), delete the files `gone`, commit all of it;
    (commit, None) or (None, error)."""
    targets = [(rel, work.path.joinpath(*rel.split("/")), text) for rel, text in sorted(writes.items())]
    made = _missing_dirs([path for _, path, _ in targets], work.git.root)
    backups: List[Tuple[Path, Optional[bytes]]] = []
    tmps: List[Path] = []
    try:
        olds = [path.read_bytes() if path.exists() else None for _, path, _ in targets]
        for _, path, text in targets:
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = _tmp(path)
            tmps.append(tmp)
            with open(tmp, "wb") as f:
                f.write(text.encode("utf-8"))
                f.flush()
                os.fsync(f.fileno())
        for (_, path, _), tmp, old in zip(targets, tmps, olds):
            os.replace(tmp, path)
            backups.append((path, old))
        for rel in gone:
            path = work.path.joinpath(*rel.split("/"))
            content = path.read_bytes()
            path.unlink()
            backups.append((path, content))
    except BaseException as e:
        _restore(backups, tmps, made)
        if not isinstance(e, OSError):
            raise
        return None, "không ghi được file, thư mục việc giữ như cũ: %s" % e
    try:
        commit = work.git.commit([work.rel + "/" + rel for rel in [t[0] for t in targets] + list(gone)], message)
    except BaseException as e:
        _restore(backups, [], made)
        if not isinstance(e, GitError):
            raise
        return None, "không commit được, thư mục việc giữ như cũ: %s" % e
    return commit, None


def _remove_drafts(work: WorkDir, rels: Sequence[str]) -> None:
    for rel in rels:
        try:
            work.draft.joinpath(*rel.split("/")).unlink()
        except OSError:
            pass


def _save(
    work: WorkDir,
    state: State,
    outputs: Mapping[str, str],
    docs: Mapping[str, Doc],
    message: str,
    built_from: Optional[Mapping[str, str]],
    drafts: Sequence[str],
    person: Optional[int] = None,
    record: Optional[approvals.Record] = None,
    gone: Sequence[str] = (),
) -> SaveResult:
    """Scan, write, record in `state.json`, commit. `outputs` are checked already and normalised.

    `record`: a person's record, appended to `approvals.json` in the same commit. `gone`: saved files to delete
    in it."""
    secrets = [(rel, hit) for rel, text in sorted(outputs.items()) for hit in scan_secrets(text)]
    if secrets:
        return SaveResult(False, [], secrets)
    also: Dict[str, str] = {}
    if record is not None:
        try:
            also[APPROVALS_FILE] = approvals.appended(work.path / APPROVALS_FILE, record)
        except Refused as e:
            return SaveResult(False, [Problem(APPROVALS_FILE, 0, str(e))], [])

    texts = work.texts()
    saved = dict(texts)
    texts.update(outputs)
    for rel, text in outputs.items():
        state.files[rel] = digest(text)
    for rel in gone:
        texts.pop(rel, None)
        state.files.pop(rel, None)
    for doc in docs.values():
        _record_ids(doc, state)
    if person is not None:
        state.person_sources[str(person)] = digest(outputs[source_path(person)])
    for artifact in sorted({a for a in map(artifact_of, outputs) if a is not None}):
        entry: Dict[str, Any] = dict(state.artifacts.get(artifact, {}))
        entry["version"] = _version(texts, artifact)
        entry["parts"] = _parts(texts, artifact)
        if built_from is not None:
            entry["built_from"] = dict(built_from)
            # the parts of each input handed over, while the input still is that version: what a later
            # change is compared with (`aw.redo`). An input that has moved on keeps what was recorded
            # before, so that saving ahead of `next` loses nothing of the redo list
            old = entry.get("built_parts")
            old = old if isinstance(old, dict) else {}
            entry["built_parts"] = {
                name: _parts(texts, name) if _version(texts, name) == version else old[name]
                for name, version in built_from.items()
                if _version(texts, name) == version or name in old
            }
        state.artifacts[artifact] = entry

    state_text = state.to_text()
    hits = scan_secrets(state_text)
    if hits:
        return SaveResult(False, [], [(STATE_FILE, hit) for hit in hits])

    # a file already holding the text on disk (edited by hand, then saved) still has to be committed
    # when HEAD holds something else: `state.json` records its digest
    writes = {
        rel: text
        for rel, text in outputs.items()
        if saved.get(rel) != text or work.git.show("HEAD", work.rel + "/" + rel) != text.encode("utf-8")
    }
    writes.update(also)
    if work.read(STATE_FILE) != state_text:
        writes[STATE_FILE] = state_text
    commit: Optional[str] = None
    if writes or gone:
        commit, error = _write_and_commit(work, writes, message, gone)
        if error is not None:
            return SaveResult(False, [Problem(work.rel, 0, error)], [])
    _remove_drafts(work, drafts)
    return SaveResult(True, [], [], commit)


def _load_state(work: WorkDir) -> Tuple[Optional[State], List[Problem]]:
    try:
        return State.load(work.path), []
    except StateError as e:
        return None, [Problem(STATE_FILE, 0, str(e))]


# --- the save commands -----------------------------------------------------------------------------


def save_files(
    work: WorkDir,
    drafts: Mapping[str, str],
    message: str,
    human_values: Optional[Mapping[str, str]] = None,
    built_from: Optional[Mapping[str, str]] = None,
    record: Optional[approvals.Record] = None,
    keep_drafts: bool = False,
    change: Optional[Callable[[State], None]] = None,
    high_records: Optional[Sequence[approvals.Record]] = None,
    engine: bool = False,
    records: Optional[Mapping[str, str]] = None,
) -> SaveResult:
    """Save Markdown artifacts (path in the work directory -> draft text) together, or none of them.

    `human_values`: the † fields as recorded (`<id|head>.<Field>` -> value); empty means every such
    field must hold its default. `built_from`: the input versions handed to the agent, recorded for
    every artifact saved. `record`: the person's record that wrote a † field, committed along;
    `keep_drafts`: the drafts of these files stay (a person's command writes the saved file only);
    `change`: a change of `state.json` that goes into the same commit. `high_records`: given when the
    job is `high`, the records `design.md` is held against: only the person chooses (`_check_high`).
    Sources go through `save_sources`. `engine`: the engine writes what only it may write in a report.
    `records`: JSON files of the engine (path -> text) that go into the same commit.
    """
    state, problems = _load_state(work)
    if state is None:
        return SaveResult(False, problems, [])
    # first, so that no message about the format can quote a secret
    secrets = [(rel, hit) for rel, raw in sorted(drafts.items()) for hit in scan_secrets(normalise_str(raw))]
    if secrets:
        return SaveResult(False, [], secrets)
    outputs: Dict[str, str] = {}
    docs: Dict[str, Doc] = {}
    for rel, raw in sorted(drafts.items()):
        spec = spec_for(rel) if _safe(rel) else None
        if _SOURCE_FILE.fullmatch(rel):
            problems.append(Problem(rel, 0, "nguồn được lưu cùng `work-item.md`, để máy chia đoạn, bỏ secret và che dữ liệu cá nhân"))
            continue
        if spec is DIRECTIVES and not engine:
            problems.append(Problem(rel, 0, "chỉ engine ghi file này: nó giữ nguyên văn lời người; agent nói lời đó là gì bằng `aw directive`"))
            continue
        if spec is None:
            known = ", ".join("`%s`" % name for name in SAVEABLE)
            problems.append(Problem(rel, 0, "không lưu được file này; lưu được: %s" % known))
            continue
        text = normalise_str(raw)
        doc, found = _prepare(work, state, rel, spec, text, human_values or {})
        saved_doc, unsure = _saved_doc(work, state, rel, spec)
        if not unsure:
            found = found + _check_machine(doc, saved_doc, rel) + _kept_blocking(doc, saved_doc, rel)
            if not engine:
                found += _review_machine(doc, saved_doc, rel) + _review_kept(work, doc, rel)
                found += _comments_kept(doc, saved_doc, rel)
        problems += found
        if high_records is not None and spec is DESIGN and not found:
            problems += _check_high(doc, high_records, rel)
        outputs[rel] = text
        docs[rel] = doc
    if problems:
        return SaveResult(False, problems, [])
    if WORK_ITEM_FILE in docs:
        problems = _check_person(work, state, docs[WORK_ITEM_FILE], None)
        if problems:
            return SaveResult(False, problems, [])
    if change is not None:
        change(state)
    outputs.update(records or {})
    return _save(work, state, outputs, docs, message, built_from, [] if keep_drafts else sorted(drafts), record=record)


def save_record(work: WorkDir, record: approvals.Record, message: str) -> SaveResult:
    """Append a person's record to `approvals.json` and commit it, by the save path."""
    state, problems = _load_state(work)
    if state is None:
        return SaveResult(False, problems, [])
    return _save(work, state, {}, {}, message, None, [], record=record)


def _split(text: str) -> List[str]:
    """The paragraphs of a source: each block (paragraph, list item, table, code block, heading) alone.

    Lines no block holds (a table without its separator line) are a paragraph of their own: no text is lost.
    """
    lines = text.split("\n")
    blocks, _ = lex_blocks(text)
    spans = [(b.line, b.end_line) for b in blocks]
    covered = {n for start, end in spans for n in range(start, end + 1)}
    run: List[int] = []
    for number, line in enumerate(lines, start=1):
        if number not in covered and line.strip():
            run.append(number)
            continue
        if run:
            spans.append((run[0], run[-1]))
            run = []
    if run:
        spans.append((run[0], run[-1]))
    return [t for t in ("\n".join(lines[a - 1 : b]).strip("\n") for a, b in sorted(spans)) if t.strip()]


_KEY_BEGIN = re.compile(r"-{4,5} ?BEGIN [A-Z0-9 ]{0,40}PRIVATE KEY(?: BLOCK)? ?-{4,5}")
_KEY_END = re.compile(r"-{4,5} ?END [A-Z0-9 ]{0,40}PRIVATE KEY(?: BLOCK)? ?-{4,5}")


def _opens_key(chunk: str) -> bool:
    """A private key begins in `chunk` and does not end there."""
    begins = [m.start() for m in _KEY_BEGIN.finditer(chunk)]
    ends = [m.start() for m in _KEY_END.finditer(chunk)]
    return bool(begins) and (not ends or max(ends) < max(begins))


def _join_keys(chunks: List[str]) -> List[str]:
    """A private key is one paragraph from its BEGIN line through its END line (or the end of the
    source), whatever blank lines it holds, so that the whole of it is redacted."""
    out: List[str] = []
    i = 0
    while i < len(chunks):
        chunk = chunks[i]
        i += 1
        # until no key is left open: one key may end where the next begins
        while i < len(chunks) and _opens_key(chunk):
            chunk += "\n\n" + chunks[i]
            i += 1
        out.append(chunk)
    return out


def quoted(text: str) -> str:
    """Source text unchanged to the eye, but unable to hide anything: a backslash goes before each
    place where a renderer would hide text (HTML, link reference definitions), read as quoted."""
    return visible(_quote(text.replace("<!--", "<\\!--")))


# the form `_save_sources` writes, at the start of a draft: the text was packed by hand, and would be quoted twice
_PACKED = re.compile(r"\s*(?:# Source [0-9]+[ \t]*\n\s*)?## P[0-9]+[ \t]*\n\s*>")


def _quote(text: str) -> str:
    return "\n".join("> " + line if line else ">" for line in text.split("\n"))


def save_sources(
    work: WorkDir,
    drafts: Mapping[int, str],
    masking: Masking,
    message: str = "aw: lưu nguồn",
    human_values: Optional[Mapping[str, str]] = None,
    built_from: Optional[Mapping[str, str]] = None,
) -> SaveResult:
    """Save source texts (number -> raw text) as `sources/<n>.md` together with `work-item.md`.

    Each block of a source becomes a paragraph `## P<m>` quoted verbatim. A block holding a secret
    becomes `> [redacted: secret]` as a whole and the work item gets a `NOTICE-n` for it; personal
    data is masked as `masking` (on/off, patterns) says. The work item is its draft if there is one,
    else the saved file; all files are saved together or none. A source the person typed is never
    written here (`_check_person`).
    """
    return _save_sources(work, drafts, masking, message, human_values, built_from)


def save_person_source(
    work: WorkDir, number: int, text: str, masking: Masking, message: str, item_text: Optional[str]
) -> SaveResult:
    """Save what a person typed as source `number` and record it as theirs; for `aw source add` only.

    `item_text`: the saved work item with the row added, saved along (its draft is left alone). None
    while no work item is saved: only the source is saved, and a secret refuses it, there being no
    place for a `NOTICE`. An existing source is never written over.
    """
    return _save_sources(work, {number: text}, masking, message, None, None, item_text, person=number)


def _save_sources(
    work: WorkDir,
    drafts: Mapping[int, str],
    masking: Masking,
    message: str,
    human_values: Optional[Mapping[str, str]],
    built_from: Optional[Mapping[str, str]],
    item_text: Optional[str] = None,
    person: Optional[int] = None,
) -> SaveResult:
    source_only = person is not None and item_text is None
    state, problems = _load_state(work)
    if state is None:
        return SaveResult(False, problems, [])
    # checked before any number is spelled out: a huge one cannot even be formatted
    if not all(1 <= number <= MAX_SOURCE_NUMBER for number in drafts):
        range_problem = "số nguồn phải từ 1 tới %d" % MAX_SOURCE_NUMBER
        return SaveResult(False, [Problem("sources", 0, range_problem)], [])
    refused = _written_by_the_person(state, sorted(drafts))
    if person is not None and (work.read(source_path(person)) is not None):
        refused.append(Problem(source_path(person), 0, "nguồn %d đã có; không ghi đè" % person))
    if refused:
        return SaveResult(False, refused, [])
    used_drafts: List[str] = []
    draft = work.draft / WORK_ITEM_FILE
    if source_only:
        item_text = ""  # no work item is read or written
    elif item_text is None:
        try:
            if draft.is_file():
                item_text = normalise(draft.read_bytes())
                used_drafts.append(WORK_ITEM_FILE)
            else:
                item_text = work.read(WORK_ITEM_FILE)
        except UnicodeDecodeError:
            return SaveResult(False, [Problem(WORK_ITEM_FILE, 0, "nháp không phải UTF-8")], [])
        except OSError as e:
            unread = "không đọc được work item: %s" % e.strerror
            return SaveResult(False, [Problem(WORK_ITEM_FILE, 0, unread)], [])
    if item_text is None:
        missing = "chưa có nháp hay bản đã lưu của `work-item.md`; nguồn được lưu cùng nó"
        return SaveResult(False, [Problem(WORK_ITEM_FILE, 0, missing)], [])
    secrets = [(WORK_ITEM_FILE, hit) for hit in scan_secrets(item_text)]
    if secrets:
        return SaveResult(False, [], secrets)
    item, found = parse(WORK_ITEM, item_text, WORK_ITEM_FILE)
    saved_item, unsure = _saved_doc(work, state, WORK_ITEM_FILE, WORK_ITEM)
    if unsure:
        return SaveResult(False, unsure, [])
    if source_only:
        found = []
    else:
        found += _check_machine(item, saved_item, WORK_ITEM_FILE)
    if found:
        return SaveResult(False, found, [])

    enabled, patterns = masking
    # from what the engine saved, never from the draft
    saved_notices = [i for i in (saved_item.items if saved_item else []) if _number(i.id, NOTICE_PREFIX) is not None]
    numbers = [n for n in (_number(i.id, NOTICE_PREFIX) for i in saved_notices) if n is not None]
    next_notice = max([state.ids.get(NOTICE_PREFIX, 0)] + numbers) + 1
    noticed = {i.fields.get("Paragraph") for i in saved_notices}
    outputs: Dict[str, str] = {}
    for number, raw in sorted(drafts.items()):
        rel = source_path(number)
        chunks = _join_keys(_split(normalise_str(raw)))
        if not chunks:
            problems.append(Problem(rel, 0, "nguồn rỗng"))
            continue
        if person is None and _PACKED.match(normalise_str(raw)):  # what a person typed is kept as typed
            packed = "nháp nguồn phải là chữ thô của nguồn: bỏ tiêu đề `# Source`, `## P<số>` và dấu `>`, máy tự chia đoạn và trích"
            problems.append(Problem(rel, 0, packed))
            continue
        out = ["# Source %d" % number]
        for m, chunk in enumerate(chunks, start=1):
            pointer = "src:%d.%d" % (number, m)
            hits = scan_secrets(chunk)
            if hits and source_only:
                return SaveResult(False, [], [(rel, hit) for hit in hits])
            if hits:
                body = "> " + REDACTED_SECRET
                if pointer not in noticed:
                    item.add_item("%s-%d" % (NOTICE_PREFIX, next_notice), {"Paragraph": pointer}, NOTICE_TEXT)
                    noticed.add(pointer)
                    next_notice += 1
            else:
                try:
                    chunk = mask_pii(chunk, patterns, enabled)
                except ValueError as e:
                    return SaveResult(False, [Problem(rel, 0, str(e))], [])
                body = quoted(chunk)
            out.append("## P%d\n%s" % (m, body))
        outputs[rel] = normalise_str("\n\n".join(out))
        used_drafts.append(rel)
    if not source_only:
        outputs[WORK_ITEM_FILE] = render(item)
    try:
        approved = approved_sources(work)
    except Refused as e:
        return SaveResult(False, [Problem(APPROVALS_FILE, 0, str(e))], [])
    for rel in sorted(outputs):
        if rel in approved and approved[rel] != {digest(outputs[rel])}:
            problems.append(
                Problem(rel, 0, "nguồn này đã nằm trong dấu xác nhận work item nên không sửa được; nguồn đổi thì thêm nguồn mới có `Replaces`")
            )

    docs: Dict[str, Doc] = {}
    for rel, text in sorted(outputs.items()):
        spec = SOURCE if rel != WORK_ITEM_FILE else WORK_ITEM
        doc, found = _prepare(work, state, rel, spec, text, human_values or {})
        problems += found
        docs[rel] = doc
    if WORK_ITEM_FILE in docs:
        problems += _check_person(work, state, docs[WORK_ITEM_FILE], person)
    if problems:
        return SaveResult(False, problems, [])
    return _save(work, state, outputs, docs, message, built_from, used_drafts, person)


def save_without_source(work: WorkDir, number: int, item_text: Optional[str], message: str) -> SaveResult:
    """Delete source `number`, which no approval holds, and save `item_text`, the saved work item without it (None:
    no work item is saved). The caller has checked that it may go (`aw.work.drop_source`)."""
    state, problems = _load_state(work)
    if state is None:
        return SaveResult(False, problems, [])
    state.person_sources.pop(str(number), None)
    outputs: Dict[str, str] = {}
    docs: Dict[str, Doc] = {}
    if item_text is not None:
        outputs[WORK_ITEM_FILE] = normalise_str(item_text)
        docs[WORK_ITEM_FILE], problems = parse(WORK_ITEM, outputs[WORK_ITEM_FILE], WORK_ITEM_FILE)
        problems += _check_person(work, state, docs[WORK_ITEM_FILE], None)
        if problems:
            return SaveResult(False, problems, [])
    return _save(work, state, outputs, docs, message, None, [], gone=[source_path(number)])


def approved_sources(work: WorkDir) -> Dict[str, Set[str]]:
    """`sources/<n>.md` -> the digests the `approve` records of the work item hold for it (CAP-plan-05).

    Every approval counts, not only the one in force: a source once confirmed is never rewritten.
    Raises Refused when `approvals.json` cannot be read.
    """
    return sources_in(approvals.load(work.path / APPROVALS_FILE))


def sources_in(records: Sequence[approvals.Record]) -> Dict[str, Set[str]]:
    """`approved_sources` of these records."""
    found: Dict[str, Set[str]] = {}
    for record in records:
        if record.kind not in ("approve", approvals.RULE) or record.target != WORK_ITEM.kind or not record.parts:
            continue
        for rel, value in record.parts.items():
            if isinstance(rel, str) and _SOURCE_FILE.fullmatch(rel):
                found.setdefault(rel, set()).add(str(value))
    return found


def save_json(
    work: WorkDir, rel: str, obj: Any, message: str, change: Optional[Callable[[State], None]] = None
) -> SaveResult:
    """Save one JSON record of the work (evidence, judgement…) by the same path: scan, write, state, commit.

    `change` edits `state.json` in the same commit (what the engine notes about the record)."""
    if not _safe(rel) or not rel.endswith(".json") or rel.casefold() in {u.casefold() for u in UNTRACKED}:
        return SaveResult(False, [Problem(rel, 0, "không lưu được file JSON ở đường dẫn này")], [])
    state, problems = _load_state(work)
    if state is None:
        return SaveResult(False, problems, [])
    if change is not None:
        change(state)
    return _save(work, state, {rel: dumps(obj)}, {}, message, None, [])


def save_state(work: WorkDir, change: Callable[[State], None], message: str) -> SaveResult:
    """Change only `state.json`, by the same path (scan, write, commit); nothing is committed when it
    stays the same."""
    state, problems = _load_state(work)
    if state is None:
        return SaveResult(False, problems, [])
    change(state)
    return _save(work, state, {}, {}, message, None, [])


def save_start(work: WorkDir, proposed_base: str, target: str, message: str = "aw: bắt đầu việc") -> SaveResult:
    """The first `state.json` of a work: the proposed base (a commit or `none`) and the target branch."""
    state, problems = _load_state(work)
    if state is None:
        return SaveResult(False, problems, [])
    state.proposed_base = proposed_base
    state.other["target"] = target
    return _save(work, state, {}, {}, message, None, [])


def write_draft(work: WorkDir, rel: str, text: str) -> SaveResult:
    """Write a draft the engine prepares (in `.aw/draft/`, which git ignores): scanned, atomic, not committed."""
    if not _safe(rel):
        return SaveResult(False, [Problem(rel, 0, "không ghi được nháp ở đường dẫn này")], [])
    text = normalise_str(text)
    secrets = [(rel, hit) for hit in scan_secrets(text)]
    if secrets:
        return SaveResult(False, [], secrets)
    try:
        write_atomic(work.draft.joinpath(*rel.split("/")), text)
    except OSError as e:
        return SaveResult(False, [Problem(rel, 0, "không ghi được nháp: %s" % e)], [])
    return SaveResult(True, [], [])


def tampered(work: WorkDir) -> List[str]:
    """Files of the work (but `state.json`, `approvals.json`) whose content differs from `state.json`.

    A file not recorded there, or recorded but gone, counts too.
    """
    state = State.load(work.path)
    on_disk: Dict[str, Optional[str]] = {}
    if work.path.is_dir():
        for path in work.path.rglob("*"):
            rel = path.relative_to(work.path).as_posix()
            if not path.is_file() or rel in UNTRACKED:
                continue
            try:
                on_disk[rel] = digest(normalise(path.read_bytes()))
            except (OSError, UnicodeDecodeError):
                on_disk[rel] = None
    recorded = {rel: d for rel, d in state.files.items() if rel not in UNTRACKED}
    return sorted(rel for rel in set(on_disk) | set(recorded) if on_disk.get(rel) != recorded.get(rel))


def save_import(work: WorkDir, artifact: str, text: str, message: str) -> SaveResult:
    """Commit what the person gave `aw import` as `imports/<artifact>.md`; never over an earlier one."""
    rel = "imports/%s.md" % artifact
    if work.read(rel) is not None:
        return SaveResult(False, [Problem(rel, 0, "đã có; không ghi đè")], [])
    state, problems = _load_state(work)
    if state is None:
        return SaveResult(False, problems, [])
    return _save(work, state, {rel: text}, {}, message, None, [])  # recorded in `state.files`: not "tampered"
