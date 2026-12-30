"""Records of what a person approved (spec SP3a §5.7) and the fields only a person writes (†).

A record binds to a digest: it holds only while that digest is the one of the content it names.
`stamp` does not show anything: its caller shows the content and gives the digest of those very bytes.
A record is made only after a person at an interactive terminal typed `yes`.

Accepted limit (spec SP3a §5.7): without signatures, an agent that writes a record file itself is
only found out in the git history.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Iterator, List, Mapping, Optional, Sequence, Set

from aw.console import Console, Refused, require_human
from aw.formats.read import Doc
from aw.git import Git
from aw.secrets import scan_secrets
from aw.state import dumps, rescue, write_atomic

FORMAT = 1
KINDS = ("approve", "confirm", "set", "reject")  # the words of the person: what is asked for when no kind is named
VALUE_KINDS = ("set", "confirm")  # kinds that may write † fields
RULE = "rule"  # a decision by a rule the person set (`aw.ruled`), never a word of theirs
_RULED = {"Choice": "review-report", "Durable": None}  # † fields a rule may write -> the only artifact, None: any that has it
PROMPT = "Gõ yes để ghi dấu: "
_KEYS = ("kind", "target", "digest", "parts", "by", "at", "note", "signature")
_AT = ("%Y-%m-%dT%H:%M:%S.%fZ", "%Y-%m-%dT%H:%M:%SZ")


@dataclass
class Record:
    """`extra` holds the further keys of a record (such as `differs`), beside the others in the JSON.

    A record that writes † fields has `extra["artifact"]` (the kind of the file: `requirements`…) and
    `extra["values"]` (`<id|head>.<Field>` -> value).
    """

    kind: str
    target: str
    digest: str
    parts: Optional[Dict[str, str]]
    by: Dict[str, str]  # name, email
    at: str
    note: Optional[str]
    signature: Optional[str] = None
    extra: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            **self.extra,
            "kind": self.kind,
            "target": self.target,
            "digest": self.digest,
            "parts": self.parts,
            "by": self.by,
            "at": self.at,
            "note": self.note,
            "signature": self.signature,
        }

    @classmethod
    def from_dict(cls, data: Any) -> "Record":
        """ValueError when `data` is not the shape of a record."""
        if not isinstance(data, dict):
            raise ValueError("bản ghi không phải đối tượng")
        for key in ("kind", "target", "digest", "at"):
            if not isinstance(data.get(key), str):
                raise ValueError("bản ghi thiếu `%s`" % key)
        if data["kind"] not in (*KINDS, RULE):
            raise ValueError("bản ghi có `kind` lạ")
        by = data.get("by")
        if not isinstance(by, dict) or not all(isinstance(by.get(k), str) and by[k] for k in ("name", "email")):
            raise ValueError("bản ghi thiếu tên và email ở `by`")
        parts = data.get("parts")
        if parts is not None and not isinstance(parts, dict):
            raise ValueError("`parts` của bản ghi sai hình")
        for key in ("note", "signature"):
            if data.get(key) is not None and not isinstance(data[key], str):
                raise ValueError("`%s` của bản ghi sai hình" % key)
        return cls(
            data["kind"],
            data["target"],
            data["digest"],
            parts,
            by,
            data["at"],
            data.get("note"),
            data.get("signature"),
            {k: v for k, v in data.items() if k not in _KEYS},
        )


def confirm(console: Console, git: Git, prompt: str = PROMPT) -> Dict[str, str]:
    """The person at the terminal agrees: who they are (`who`). Refused otherwise."""
    require_human(console)
    by = who(console, git)
    if console.ask(prompt) != "yes":
        raise Refused("không ghi dấu: câu trả lời không phải `yes`")
    return by


def who(console: Console, git: Git) -> Dict[str, str]:
    """The person as git names them, with how their word came when the console says so (`console.mark`:
    typed in an agent session, the code of the package, the words)."""
    return {**getattr(console, "mark", {}), **identity(git)}


def identity(git: Git) -> Dict[str, str]:
    user = git.user()
    if user is None:
        raise Refused(
            "git chưa biết bạn là ai nên không ghi dấu được; đặt rồi chạy lại: "
            '`git config user.name "Tên của bạn"` và `git config user.email "email của bạn"`'
        )
    return {"name": user[0], "email": user[1]}


def record(
    kind: str,
    target: str,
    digest: str,
    by: Mapping[str, str],
    parts: Optional[Mapping[str, str]] = None,
    note: Optional[str] = None,
    extra: Optional[Mapping[str, Any]] = None,
    after: Optional[datetime] = None,
) -> Record:
    """A record made now; only for the commands of a person, after `confirm`, and for `aw.ruled`.

    `after`: the time of the newest record it supersedes. The new one is later than that, even where
    the clock of the machine that made the old one was ahead.
    """
    if kind not in (*KINDS, RULE):
        raise ValueError("kind lạ: %s" % kind)
    extra = dict(extra or {})
    if set(extra) & set(_KEYS):
        raise ValueError("`extra` trùng tên trường của bản ghi")
    now = datetime.now(timezone.utc)
    if after is not None and now <= after:
        try:
            now = after + timedelta(microseconds=1)
        except OverflowError:
            raise Refused("không ghi dấu: đã có bản ghi cho `%s` đề thời điểm không thể vượt qua" % target) from None
    at = now.strftime(_AT[0])
    return Record(kind, target, digest, None if parts is None else dict(parts), dict(by), at, note, None, extra)


def moment(at: str) -> Optional[datetime]:
    """The time a record says it was made; None when it cannot be read."""
    for form in _AT:
        try:
            return datetime.strptime(at, form).replace(tzinfo=timezone.utc)
        except ValueError:
            pass
    return None


def stamp(
    console: Console,
    git: Git,
    kind: str,
    target: str,
    digest: str,
    parts: Optional[Mapping[str, str]] = None,
    note: Optional[str] = None,
    extra: Optional[Mapping[str, Any]] = None,
) -> Record:
    """Ask the person to agree to `digest` of `target`, which the caller has just shown. Nothing is written."""
    return record(kind, target, digest, confirm(console, git), parts, note, extra)


def by_time(records: Sequence[Record]) -> List[Record]:
    """The records whose `at` can be read, oldest first (list order among equal times)."""
    timed = [(at, k, r) for k, r in enumerate(records) for at in [moment(r.at)] if at is not None]
    return [r for _, _, r in sorted(timed, key=lambda t: (t[0], t[1]))]


def in_force(records: Sequence[Record], target: str, kinds: Sequence[str] = KINDS) -> Optional[Record]:
    """The newest record (by `at`) about `target` among `kinds`.

    None when there is none, or the newest ones disagree (same time, other digest or kind). A record
    whose time cannot be read does not count. By time, not by place in the file: a person's newer
    word supersedes the older one, so content brought back to a version approved before is not
    approved again by that old record (spec SP3a §5.7, as D-093 for the declaration).
    """
    newest: List[Record] = []
    newest_at = None
    for found in records:
        at = moment(found.at)
        if found.target != target or found.kind not in kinds or at is None:
            continue
        if newest_at is None or at > newest_at:
            newest, newest_at = [found], at
        elif at == newest_at:
            newest.append(found)
    if not newest or len({(r.digest, r.kind) for r in newest}) != 1:
        return None
    return newest[0]


def valid(records: Sequence[Record], target: str, digest: str, kinds: Sequence[str] = KINDS) -> Optional[Record]:
    """The record in force for `target` (`in_force` among `kinds`) when it is about exactly this
    content and is no `reject`; None otherwise."""
    found = in_force(records, target, kinds)
    if found is None or found.kind == "reject" or found.digest != digest:
        return None
    return found


def human_values(records: Sequence[Record], doc: Doc) -> Dict[str, str]:
    """The † fields of this kind of file as recorded (`<id|head>.<Field>` -> value), newer records
    (by `at`) winning; a record whose time cannot be read does not count.

    This is what the fields must hold, for the save path. Whether the person's word still covers the
    content around them is a matter of `valid`. What a rule decided counts for the fields rules may write, on the item
    the record names, and only while the person said nothing about that field.
    """
    values: Dict[str, str] = {}
    said: Set[str] = set()
    for found in by_time(records):
        if found.kind not in (*VALUE_KINDS, RULE) or found.extra.get("artifact") != doc.spec.kind:
            continue
        written = found.extra.get("values")
        new = {k: v for k, v in written.items() if isinstance(k, str) and isinstance(v, str)} if isinstance(written, dict) else {}
        if found.kind == RULE:
            new = {k: v for k, v in new.items() if k not in said and _ruled(found.target, k, doc.spec.kind)}
        else:
            said |= set(new)
        values.update(new)
    return values


def _ruled(target: str, key: str, artifact: str) -> bool:
    owner, _, name = key.rpartition(".")
    return name in _RULED and _RULED[name] in (None, artifact) and target == "%s:%s" % (artifact, owner)


def _strings(value: Any) -> Iterator[str]:
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for key, item in value.items():
            yield from _strings(key)
            yield from _strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from _strings(item)


def text_of(found: Record) -> str:
    """The JSON text of one record, secret-scanned (INV-015); Refused when it holds a secret."""
    data = found.to_dict()
    text = dumps(data)
    # each string as typed too: JSON escaping may hide its shape
    kinds = sorted({hit.kind for s in [text, *_strings(data)] for hit in scan_secrets(s)})
    if kinds:
        raise Refused("không ghi dấu: bản ghi có secret (%s)" % ", ".join(kinds))
    return text


def _read(path: Path) -> Dict[str, Any]:
    try:
        raw = path.read_bytes()
    except FileNotFoundError:
        return {"format": FORMAT, "work": path.parent.name, "records": []}
    except OSError as e:
        raise Refused("không đọc được %s: %s" % (path, e)) from e
    try:
        data = json.loads(raw.decode("utf-8"))
        if not isinstance(data, dict) or data.get("format") != FORMAT or not isinstance(data.get("records"), list):
            raise ValueError("không đúng hình `format` %d" % FORMAT)
        for item in data["records"]:
            Record.from_dict(item)
    except ValueError as e:
        raise Refused("%s hỏng: %s%s" % (path, e, rescue(path))) from e
    return data


def load(path: Path) -> List[Record]:
    """The records of an `approvals.json`, oldest first; none when there is no file."""
    return [Record.from_dict(item) for item in _read(path)["records"]]


def appended(path: Path, new: Record) -> str:
    """The text of `approvals.json` with `new` added at the end (the old records stay as they are).

    Refused when the file cannot be read or the record holds a secret. Nothing is written.
    """
    text_of(new)
    data = _read(path)
    data["records"] = [*data["records"], new.to_dict()]
    return dumps(data)


def record_id(found: Record) -> str:
    """What names a record for good: the digest of its canonical JSON, every field included (spec SP4d2 §5.1)."""
    text = json.dumps(found.to_dict(), sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return "sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()


def records_in_file(raw: bytes) -> List[Record]:
    """The records of the bytes of an `approvals.json`, whatever state it is in: a file that cannot be
    read gives none, a record of the wrong shape is left out. Never raises."""
    try:
        data = json.loads(raw.decode("utf-8"))
    except (ValueError, RecursionError):
        return []
    if not isinstance(data, dict) or data.get("format") != FORMAT or not isinstance(data.get("records"), list):
        return []
    found: List[Record] = []
    for item in data["records"]:
        try:
            found.append(Record.from_dict(item))
        except (ValueError, TypeError, AttributeError):
            continue
    return found


def newest_at(records: Sequence[Record], target: str) -> Optional[datetime]:
    """The latest time any record about `target` says it was made; None when there is none."""
    times = [at for r in records if r.target == target for at in [moment(r.at)] if at is not None]
    return max(times) if times else None


def append(path: Path, new: Record) -> None:
    """Add one record at the end of `approvals.json` (the old ones stay as they are), atomically.

    Not committed: the command that stamps commits it with what it changed.
    """
    text = appended(path, new)
    try:
        write_atomic(path, text)
    except OSError as e:
        raise Refused("không ghi được %s: %s" % (path, e)) from e
