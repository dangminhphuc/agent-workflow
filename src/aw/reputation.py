"""The dependency reputation check (spec SP4d1 §5.5): the contract `aw-reputation/1` of the `check` command of the
repo, and the rules the engine applies to its answers. The engine calls no network; the command does."""

from __future__ import annotations

import json
import os
import re
import tempfile
from dataclasses import dataclass
from datetime import date
from typing import Any, Dict, List, Optional, Sequence, Tuple

from aw.checks import Context
from aw.deps import Dep, key
from aw.git import Git
from aw.secrets import scan_secrets

FORMAT = "aw-reputation/1"
REQUEST_FORMAT = "aw-reputation-request/1"
MAX_RESULTS = 20000
_DAY = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
Answers = Dict[Tuple[str, str, str], Dict[str, Any]]


class ReputationError(Exception):
    pass


@dataclass(frozen=True)
class Verdict:
    item: str  # `dep:<ecosystem>:<name>@<version>:<check>`
    ok: bool
    why: str


def item_of(dep: Dep, check: str) -> str:
    return "dep:%s:%s@%s:%s" % (dep.ecosystem, dep.name, dep.version, check)


def read(raw: bytes) -> Answers:
    """The answers of an `aw-reputation/1` report by (ecosystem, name key, version); ReputationError otherwise."""
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError, RecursionError) as e:
        raise ReputationError("báo cáo danh tiếng không phải JSON") from e
    if not isinstance(data, dict) or data.get("format") != FORMAT:
        raise ReputationError("báo cáo danh tiếng phải có `format` là `%s`" % FORMAT)
    results = data.get("results")
    if not isinstance(results, list) or len(results) > MAX_RESULTS:
        raise ReputationError("`results` phải là danh sách")
    out: Answers = {}
    for found in results:
        if not isinstance(found, dict):
            raise ReputationError("mỗi kết quả phải là một đối tượng")
        names = [found.get(k) for k in ("ecosystem", "name", "version")]
        # a version may be empty: `aw-deps/1` lists a requirement with no version so
        if not all(isinstance(n, str) for n in names) or not str(names[0]).strip() or not str(names[1]).strip():
            raise ReputationError("mỗi kết quả phải có `ecosystem`, `name` và `version` (chữ; `version` có thể rỗng)")
        if any(scan_secrets(str(n)) for n in names):
            raise ReputationError("kết quả giống một secret; không ghi")
        out[(str(names[0]).strip(), key(str(names[1])), str(names[2]).strip())] = found
    return out


def _age(value: Any, today: date) -> Optional[int]:
    """Days from the day `value` (`YYYY-MM-DD`) to `today`; None when it is no day or one yet to come."""
    if not isinstance(value, str) or _DAY.fullmatch(value) is None:
        return None
    try:
        days = (today - date.fromisoformat(value)).days
    except ValueError:
        return None
    return days if days >= 0 else None


def check_all(today: date, new: Sequence[Dep], changed: Sequence[Dep], answers: Answers, min_package: int, min_version: int) -> List[Verdict]:
    """The verdicts: for each new direct dependency `exists`, `age`, `fresh`, `pinned` and `malicious`; for each
    other one added or moved to another version, `malicious`. What the command did not say blocks."""
    out: List[Verdict] = []

    def judged(dep: Dep, check: str, ok: bool, why: str) -> None:
        out.append(Verdict(item_of(dep, check), ok, "" if ok else why))

    for dep in list(new) + list(changed):
        given = answers.get((dep.ecosystem, key(dep.name), dep.version))
        say = "lệnh `check` không trả lời cho gói này"
        if dep in new:
            judged(dep, "exists", given is not None and given.get("exists") is True, say if given is None else "gói không có trên kho phân phối" if given.get("exists") is False else "không kiểm được gói có thật không")
            package = _age(given.get("package_first_published"), today) if given is not None else None
            judged(dep, "age", package is not None and package >= min_package, say if given is None else "gói mới tồn tại %s ngày, cần từ %d" % (package, min_package) if package is not None else "không biết ngày gói xuất hiện")
            version = _age(given.get("version_published"), today) if given is not None else None
            judged(dep, "fresh", version is not None and version >= min_version, say if given is None else "bản vừa phát hành %s ngày trước, cần từ %d" % (version, min_version) if version is not None else "không biết ngày phát hành bản")
            judged(dep, "pinned", dep.pinned, "file khoá phiên bản không ghim gói này theo giá trị băm")
        judged(dep, "malicious", given is not None and given.get("malicious") is False, say if given is None else "gói bị đánh dấu độc hại" if given.get("malicious") is True else "không kiểm được gói có độc hại không")
    return out


def ask(ctx: Context, git: Git, packages: Sequence[Dep]) -> Tuple[Optional[Answers], str]:
    """Run the `check` command at the tree of `git` with the packages to ask about; the request is a JSON file in
    the temporary folder of the system, its path the last argument (so the command ends with ` *`)."""
    from aw.declaration import split_command
    from aw.machine_runs import run_command

    assert ctx.declaration is not None
    command = ctx.declaration.declaration.dependency_commands().get("check")
    if command is None:
        return None, "lời khai không có lệnh `check` ở `### Dependency commands`"
    if not command.argv_text.endswith(" *"):
        return None, "lệnh `check` phải kết thúc bằng ` *` để nhận đường dẫn file danh sách"
    request = json.dumps({"format": REQUEST_FORMAT, "packages": [{"ecosystem": p.ecosystem, "name": p.name, "version": p.version} for p in packages]})
    handle, path = tempfile.mkstemp(prefix="aw-reputation-", suffix=".json")
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as f:
            f.write(request)
        ran, why = run_command(ctx, git, command, extra=[path])
    finally:
        try:
            os.unlink(path)
        except OSError:
            pass
    if why is not None:
        return None, "lệnh `check`: %s" % why
    if ran.report is None:
        return None, "lệnh `check` không ghi báo cáo"
    try:
        return read(ran.report), ""
    except ReputationError as e:
        return None, "lệnh `check`: %s" % e
