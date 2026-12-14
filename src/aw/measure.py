"""Performance targets and measurements (spec SP4c1 §5.6). A measurement report is untrusted: only
finite numbers are read from it."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Any, Dict, List, Optional, Sequence, Tuple

from aw import runner
from aw.declaration import Command, split_command
from aw.git import Git
from aw.pointers import shown
from aw.secrets import scan_secrets

TIMEOUT = 3600.0  # seconds, for one measurement command
_TARGET = re.compile(r"(\S+) (<=|>=) (-?[0-9]{1,15}(?:\.[0-9]{1,15})?) (\S+)")
_KEYS = {"metric", "value", "unit"}
_MAX_EXPONENT = 100

Values = Dict[str, Tuple[Decimal, str]]


class MeasureError(Exception):
    pass


@dataclass(frozen=True)
class Target:
    metric: str
    op: str
    value: Decimal
    unit: str


def target(text: str) -> Optional[Target]:
    """`<metric> <= <số> <đơn vị>` or `>=`, plain or in one code span; None otherwise."""
    value = text.strip()
    if len(value) > 2 and value[0] == value[-1] == "`":
        value = value[1:-1]
    m = _TARGET.fullmatch(value)
    return None if m is None else Target(m.group(1), m.group(2), Decimal(m.group(3)), m.group(4))


def _constant(_: str) -> Any:
    raise MeasureError("số đo không hữu hạn")


def _name(value: Any) -> str:
    if not isinstance(value, str) or not value or len(value) > 100 or value.split() != [value] or not value.isprintable():
        raise MeasureError("tên metric và đơn vị phải là chữ không có dấu cách")
    if scan_secrets(value):
        raise MeasureError("tên metric hay đơn vị giống secret")
    return value


def read(raw: bytes) -> Values:
    """metric -> (value, unit) of a report `[{"metric", "value", "unit"}]`; MeasureError otherwise."""
    try:
        data = json.loads(raw.decode("utf-8"), parse_float=Decimal, parse_constant=_constant)
    except (UnicodeDecodeError, ValueError, ArithmeticError, RecursionError) as e:
        raise MeasureError("báo cáo số đo không phải JSON đúng") from e
    if not isinstance(data, list) or not data:
        raise MeasureError("báo cáo số đo phải là danh sách không rỗng")
    found: Values = {}
    for entry in data:
        if not isinstance(entry, dict) or set(entry) != _KEYS:
            raise MeasureError("mỗi số đo gồm đúng `metric`, `value`, `unit`")
        value = entry["value"]
        if type(value) is int:
            value = Decimal(value)
        if not isinstance(value, Decimal) or not value.is_finite() or abs(value.adjusted()) > _MAX_EXPONENT:
            raise MeasureError("`value` phải là một số hữu hạn")
        name = _name(entry["metric"])
        if name in found:
            raise MeasureError("metric `%s` lặp lại" % name)
        found[name] = (value, _name(entry["unit"]))
    return found


def met(wanted: Target, found: Values) -> bool:
    got = found.get(wanted.metric)
    if got is None or got[1] != wanted.unit:
        return False
    return got[0] <= wanted.value if wanted.op == "<=" else got[0] >= wanted.value


def changed_files(git: Git) -> List[str]:
    """Tracked files that differ from HEAD, the work directories left out."""
    return [p for p in git.run("diff", "--name-only", "-z", "HEAD").split("\0") if p and not p.startswith("docs/aw/")]


def run(
    git: Git, commands: Sequence[Command], masking: Tuple[bool, List[str]], nothing: Optional[List[str]] = None
) -> Tuple[Values, Optional[str]]:
    """Run every measurement command at the tree of `git`: the numbers merged, or why they do not count.
    The commands that gave no result at all (`runner.Ran.nothing`) are added to `nothing` when given."""
    found: Values = {}
    if not commands:
        return {}, "lời khai không có lệnh `performance` nào"
    for command in commands:
        head = git.head("HEAD")
        before = changed_files(git)
        if before:
            return {}, "cây mã đã bị sửa trước lệnh đo (%s)" % shown(before[0])
        ran = runner.execute(git.root, command, split_command(command.argv_text), masking, timeout=TIMEOUT, git=git)
        if ran.nothing and nothing is not None:
            nothing.append(command.argv_text)
        after = changed_files(git)
        if after or git.head("HEAD") != head:
            return {}, "lệnh đo đã sửa cây mã: %s" % shown(after[0] if after else "HEAD")
        if ran.problem is not None or ran.exit_code != 0 or ran.report is None:
            return {}, ran.problem or "lệnh đo thoát với mã %s" % ran.exit_code
        try:
            numbers = read(ran.report)
        except MeasureError as e:
            return {}, str(e)
        twice = sorted(set(found) & set(numbers))
        if twice:
            return {}, "hai lệnh đo cùng trả metric `%s`" % twice[0]
        found.update(numbers)
    return found, None
