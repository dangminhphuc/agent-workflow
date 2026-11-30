"""The repo's declaration `aw/repo.md`: read it, check it, find the approved one, approve it (spec SP3c §5).

Each part (the head and every `##` section) is approved on its own, by a record that binds to the
digest of the part's text. Rules read the declaration of the base commit only (`INV-014`).

What the person is shown is the text whose digest is stamped, from one read of the file. Characters a
terminal acts on or does not show are refused, so that the text shown is the text there is.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shlex
import subprocess
import unicodedata
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Callable, Dict, List, Optional, Pattern, Sequence, Set, Tuple
from xml.etree import ElementTree

from aw import __version__, approvals
from aw.console import Console, Refused, require_human
from aw.contract import load_contract
from aw.formats import declaration as fmt
from aw.formats.read import HEAD, TODO, Doc, Problem, parse
from aw.git import Git, GitError
from aw.markdown import Block, Heading, ListItem, Paragraph, Table, lex_blocks
from aw.secrets import scan_secrets
from aw.state import write_atomic
from aw.text import digest, normalise, normalise_str

PATH = fmt.PATH
APPROVALS_DIR = "docs/aw/repo/approvals"
TARGET = "declaration:"
SIGNATURE_REFUSAL = "chữ ký chưa làm, thuộc lát SP4d"
RUN_PROMPT = "Gõ yes để chạy các lệnh trên: "
TIMEOUT = 600  # seconds for one command of a trial run
_APPROVING = ("approve", "confirm")

_ENGINE = re.compile(r"(\S+) sha256:[0-9a-f]{64}")
_FIELD = re.compile(r"([A-Z][A-Za-z0-9 -]*?):(?:[ \t]+(.*))?")
_BLANK_LEFT = re.compile(r"\bTODO\b")
_CODE = re.compile(r"(`+)(.+)\1")
_POSITIVE = re.compile(r"[1-9][0-9]*")
_RATIO = re.compile(r"[1-9][0-9]*(\.[0-9]+)?|0\.[0-9]*[1-9][0-9]*")
_OFF = re.compile(r"off\s*(?:—|-|:)\s*\S.*")


@dataclass(frozen=True)
class Command:
    """A row of `Commands`. `argv_text` is the command as declared (a trailing ` *` allows more arguments)."""

    stage: str
    kind: str
    argv_text: str
    report: Optional[str]


@dataclass
class Declaration:
    """A declaration that passed every check. `job` is the parsed file."""

    job: Doc
    _commands: List[Command]
    _agents: Dict[str, Optional[str]]
    _limits: Dict[str, str]
    _masking: Tuple[bool, List[str]]
    _patterns: Dict[str, List[str]]  # section -> path patterns
    _suppressions: List[str]

    def commands(self, stage: str) -> List[Command]:
        return [c for c in self._commands if c.stage == stage]

    @property
    def judge(self) -> Optional[str]:
        return self._agents.get("Judge")

    @property
    def judge_isolated(self) -> Optional[str]:
        return self._agents.get("Judge isolated")

    @property
    def review(self) -> Optional[str]:
        return self._agents.get("Review")

    def limit(self, name: str) -> str:
        """The value that applies, the default spelled out; KeyError for an unknown limit."""
        return self._limits[name]

    def masking(self) -> Tuple[bool, List[str]]:
        """On or off, and the patterns as `aw.secrets.mask_pii` takes them."""
        return self._masking[0], list(self._masking[1])

    def production(self) -> List[str]:
        return list(self._patterns.get("Production code", []))

    def sensitive(self) -> List[str]:
        return list(self._patterns.get("Sensitive code", []))

    def fence_files(self) -> List[str]:
        return list(self._patterns.get("Fence files", []))

    def inline_suppressions(self) -> List[str]:
        """The regular expressions that apply, the default set spelled out."""
        return list(self._suppressions)

    @property
    def engine(self) -> str:
        return self.job.head["Engine"]


# --- checking --------------------------------------------------------------------------------------


def _unquote(value: str) -> str:
    """`value` without the backticks around the whole of it."""
    m = _CODE.fullmatch(value.strip())
    return m.group(2).strip() if m else value.strip()


def split_command(command: str) -> List[str]:
    """The arguments of a declared command, quoted as for a POSIX shell on every system; no shell runs it.

    A trailing ` *` is not an argument. ValueError for unbalanced quotes.
    """
    argv = shlex.split(command)
    if len(argv) > 1 and command.endswith(" *"):
        argv = argv[:-1]
    return argv


def _bad_pattern(pattern: str) -> bool:
    return (
        not pattern
        or pattern.startswith("/")
        or "\\" in pattern
        or ":" in pattern
        or any(part in ("", ".", "..") for part in pattern.rstrip("/").split("/"))
    )


class _Checker:
    def __init__(self, text: str) -> None:
        self.problems: List[Problem] = []
        self.commands: List[Command] = []
        self.agents: Dict[str, Optional[str]] = {}
        self.limits: Dict[str, str] = dict(fmt.LIMITS)
        self.masking: Tuple[bool, List[str]] = (True, ["default"])
        self.patterns: Dict[str, List[str]] = {}
        self.suppressions: List[str] = list(fmt.INLINE_SUPPRESSIONS)
        self.signature_required = False
        self.sections: Dict[str, Tuple[int, List[Block]]] = {}
        current: Optional[str] = None
        for block in lex_blocks(text)[0]:
            if isinstance(block, Heading) and block.level <= 2:
                current = block.text if block.level == 2 else None
                if current is not None:
                    self.sections.setdefault(current, (block.line, []))
            elif current is not None:
                self.sections[current][1].append(block)

    def problem(self, line: int, message: str) -> None:
        self.problems.append(Problem(PATH, line, message))

    def run(self) -> None:
        checks: Dict[str, Callable[[str, int, List[Block]], None]] = {
            "Production code": self.path_list,
            "Sensitive code": self.path_list,
            "Fence files": self.path_list,
            "Commands": self.command_table,
            "Agent commands": self.agent_commands,
            "Limits": self.limit_fields,
            "Inline suppressions": self.suppression_list,
            "PII masking": self.pii,
            "Security scans": self.scans,
            "Security catalogue": self.catalogue,
            "Repository rules": self.rules,
            "Conventions": self.conventions,
            "Stage documents": self.stage_documents,
            "Knowledge documents": self.path_list,
            "Extra sources": self.extra_sources,
            "Runbook": self.runbook,
            "Signature": self.signature,
        }
        for name in fmt.SECTIONS:
            if name in self.sections:
                line, blocks = self.sections[name]
                if blocks:  # an empty section is reported by the reader
                    checks[name](name, line, blocks)

    # -- the shapes ----------------------------------------------------------------------------------

    @staticmethod
    def word(blocks: Sequence[Block]) -> Optional[str]:
        """`none` or `default` standing alone in place of the content."""
        if len(blocks) == 1 and isinstance(blocks[0], Paragraph):
            value = _unquote(blocks[0].text)
            if value in ("none", "default"):
                return value
        return None

    def items(self, name: str, blocks: Sequence[Block]) -> List[Tuple[int, str]]:
        """The one-line bullet items that make up `blocks`; anything else is a problem."""
        found = []
        for block in blocks:
            if isinstance(block, ListItem) and not block.ordered and "\n" not in block.text:
                if not _BLANK_LEFT.search(block.text):
                    found.append((block.line, block.text.strip()))
            elif not (isinstance(block, Paragraph) and block.text.strip() == TODO):
                self.problem(block.line, "`## %s`: mỗi mục là một dòng `- …`" % name)
        return found

    def fields(self, name: str, blocks: Sequence[Block], names: Sequence[str]) -> Tuple[Dict[str, Tuple[int, str]], List[Block]]:
        """The `- Name: value` items that open `blocks`, each of `names` once; and the blocks after them."""
        found: Dict[str, Tuple[int, str]] = {}
        i = 0
        while i < len(blocks):
            block = blocks[i]
            if not isinstance(block, ListItem) or block.ordered:
                break
            m = _FIELD.fullmatch(block.text)
            if m is None:
                break
            i += 1
            field = m.group(1)
            if field not in names:
                self.problem(block.line, "`## %s`: trường lạ; chỉ có %s" % (name, ", ".join("`%s`" % n for n in names)))
            elif field in found:
                self.problem(block.line, "`## %s`: trường `%s` lặp lại" % (name, field))
            else:
                found[field] = (block.line, (m.group(2) or "").strip())
        line = self.sections[name][0]
        for field in names:
            if field not in found:
                self.problem(line, "`## %s`: thiếu trường `%s`" % (name, field))
            elif not found[field][1]:
                self.problem(found[field][0], "`## %s`: trường `%s` để trống" % (name, field))
        return {k: v for k, v in found.items() if v[1] and not _BLANK_LEFT.search(v[1])}, list(blocks[i:])

    def table(
        self, name: str, blocks: Sequence[Block], columns: Tuple[str, ...], words: Sequence[str] = ("none",)
    ) -> List[Tuple[int, Dict[str, str]]]:
        """The rows of the one table that makes up `blocks`, or nothing for one of `words`."""
        if self.word(blocks) in words:
            return []
        if len(blocks) != 1 or not isinstance(blocks[0], Table) or blocks[0].header != columns:
            line = blocks[0].line if blocks else self.sections[name][0]
            wanted = " hoặc ".join(["bảng `| %s |`" % " | ".join(columns)] + ["`%s`" % w for w in words])
            self.problem(line, "`## %s`: phải là %s" % (name, wanted))
            return []
        table = blocks[0]
        rows = []
        for cells, line in zip(table.rows, table.row_lines):
            if len(cells) != len(columns) or not all(cells):
                self.problem(line, "`## %s`: mỗi dòng phải điền đủ %d ô" % (name, len(columns)))
            else:
                rows.append((line, dict(zip(columns, cells))))
        return rows

    def command(self, line: int, value: str) -> Optional[str]:
        command = _unquote(value)
        if _BLANK_LEFT.search(command):
            return None
        try:
            if not split_command(command):
                raise ValueError
        except ValueError:
            self.problem(line, "lệnh trống hay ngoặc không đóng")
            return None
        return command

    def report(self, line: int, value: str, endings: Sequence[str], required: bool) -> Optional[str]:
        report = _unquote(value)
        if _BLANK_LEFT.search(report):
            return None
        if report == "none":
            if required:
                self.problem(line, "lệnh loại này phải khai đường dẫn báo cáo ở `Report`")
            return None
        if _bad_pattern(report) or (endings and not report.endswith(tuple(endings))):
            wanted = " tận cùng bằng " + " hay ".join("`%s`" % e for e in endings) if endings else ""
            self.problem(line, "`Report` phải là `none` hoặc mẫu đường dẫn trong repo%s" % wanted)
            return None
        return report

    # -- the sections --------------------------------------------------------------------------------

    def path_list(self, name: str, line: int, blocks: List[Block]) -> None:
        if self.word(blocks) == "none":
            return
        for at, value in self.items(name, blocks):
            pattern = _unquote(value)
            if _bad_pattern(pattern):
                self.problem(at, "`## %s`: mẫu đường dẫn phải tính từ gốc repo, dùng `/`, không có `..`" % name)
            else:
                self.patterns.setdefault(name, []).append(pattern)

    def command_table(self, name: str, line: int, blocks: List[Block]) -> None:
        kinds: Set[str] = set()
        before = len(self.problems)
        for at, row in self.table(name, blocks, fmt.COMMAND_COLUMNS, words=()):
            stage, kind = _unquote(row["Stage"]), _unquote(row["Kind"])
            kinds.add(kind)
            command = self.command(at, row["Command"])
            if command == "none":
                self.problem(at, "`## Commands`: bỏ dòng không có lệnh")
                continue
            if _BLANK_LEFT.search(stage + " " + kind):
                continue
            if kind not in fmt.COMMAND_KINDS:
                self.problem(at, "`Kind` phải là một trong %s" % ", ".join("`%s`" % k for k in fmt.COMMAND_KINDS))
                continue
            if stage not in fmt.COMMAND_KINDS[kind]:
                stages = ", ".join("`%s`" % s for s in fmt.COMMAND_KINDS[kind])
                self.problem(at, "lệnh `%s` chỉ khai cho stage %s" % (kind, stages))
                continue
            report = self.report(at, row["Report"], fmt.REPORT_ENDINGS.get(kind, ()), kind in fmt.REPORT_REQUIRED)
            if command is not None:
                self.commands.append(Command(stage, kind, command, report))
        if len(self.problems) == before:
            for kind in fmt.REQUIRED_KINDS:
                if kind not in kinds:
                    self.problem(line, "`## Commands`: phải có ít nhất một lệnh `%s`" % kind)

    def agent_commands(self, name: str, line: int, blocks: List[Block]) -> None:
        if self.word(blocks) == "none":
            return
        found, rest = self.fields(name, blocks, fmt.AGENT_COMMANDS)
        self.extra(name, rest)
        for field, (at, value) in found.items():
            if _unquote(value) != "none":
                self.agents[field] = self.command(at, value)

    def extra(self, name: str, rest: Sequence[Block]) -> None:
        if rest:
            self.problem(rest[0].line, "`## %s`: nội dung lạ" % name)

    def limit_fields(self, name: str, line: int, blocks: List[Block]) -> None:
        found, rest = self.fields(name, blocks, tuple(fmt.LIMITS))
        self.extra(name, rest)
        for field, (at, raw) in found.items():
            value = _unquote(raw)
            default = fmt.LIMITS[field]
            if value.startswith("default"):
                if value != "default (%s)" % default:
                    self.problem(at, "mặc định của `%s` ở engine này là %s: viết `default (%s)`" % (field, default, default))
                continue
            if field == "Blocking severity":
                ok, wanted = value in fmt.SEVERITIES, "một trong " + ", ".join("`%s`" % s for s in fmt.SEVERITIES)
            elif field == "Over-declare ratio":
                ok, wanted = _RATIO.fullmatch(value) is not None, "số dương"
            else:
                ok, wanted = _POSITIVE.fullmatch(value) is not None, "số nguyên dương"
            if ok:
                self.limits[field] = value
            else:
                self.problem(at, "`%s` phải là %s, hoặc `default (%s)`" % (field, wanted, default))

    def regex(self, name: str, line: int, value: str) -> Optional[str]:
        pattern = _unquote(value)
        try:
            re.compile(pattern)
        except (re.error, RecursionError, OverflowError):
            self.problem(line, "`## %s`: biểu thức chính quy không hợp lệ" % name)
            return None
        return pattern

    def suppression_list(self, name: str, line: int, blocks: List[Block]) -> None:
        if self.word(blocks) == "default":
            return
        self.suppressions = []
        for at, value in self.items(name, blocks):
            if _unquote(value) == "default":
                self.suppressions += fmt.INLINE_SUPPRESSIONS
                continue
            pattern = self.regex(name, at, value)
            if pattern is not None:
                self.suppressions.append(pattern)

    def switch(self, line: int, field: str, raw: str, default: str) -> bool:
        """`on`, `off — <reason>` or `default (<default>)`."""
        value = _unquote(raw)
        if value in ("on", "default (%s)" % default):
            return True
        if _OFF.fullmatch(value):
            return False
        self.problem(line, "`%s` phải là `on`, `off — <lý do>` hoặc `default (%s)`" % (field, default))
        return True

    def pii(self, name: str, line: int, blocks: List[Block]) -> None:
        if self.word(blocks) == "default":
            return
        found, rest = self.fields(name, blocks, ("Masking",))
        on = self.switch(found["Masking"][0], "Masking", found["Masking"][1], fmt.MASKING) if "Masking" in found else True
        patterns = []
        for at, value in self.items(name, rest):
            pattern = "default" if _unquote(value) == "default" else self.regex(name, at, value)
            if pattern is not None:
                patterns.append(pattern)
        if on and not rest:
            self.problem(line, "`## PII masking`: che đang bật thì phải nêu mẫu (`- default` là bộ mặc định)")
        self.masking = (on, patterns)

    def scans(self, name: str, line: int, blocks: List[Block]) -> None:
        if self.word(blocks) == "default":
            return
        found, rest = self.fields(name, blocks, ("Dependency reputation",))
        if "Dependency reputation" in found:
            at, value = found["Dependency reputation"]
            self.switch(at, "Dependency reputation", value, fmt.DEPENDENCY_REPUTATION)
        parts: Dict[str, List[Block]] = {}
        current: Optional[List[Block]] = None
        for block in rest:
            if isinstance(block, Heading):
                if block.text not in ("Disabled groups", "Added groups") or block.text in parts:
                    self.problem(block.line, "`## %s`: mục con lạ hay lặp lại" % name)
                current = parts.setdefault(block.text, [])
            elif current is None:
                self.extra(name, [block])
            else:
                current.append(block)
        for title in ("Disabled groups", "Added groups"):
            if not parts.get(title):
                self.problem(line, "`## %s`: thiếu `### %s` (ghi `none` nếu không có)" % (name, title))
        if parts.get("Disabled groups"):
            for at, row in self.table(name, parts["Disabled groups"], fmt.DISABLED_COLUMNS):
                if not _BLANK_LEFT.search(row["Group"]) and _unquote(row["Group"]) not in fmt.SCAN_GROUPS:
                    groups = ", ".join("`%s`" % g for g in fmt.SCAN_GROUPS)
                    self.problem(at, "chỉ tắt được nhóm %s" % groups)
        if parts.get("Added groups"):
            for at, row in self.table(name, parts["Added groups"], fmt.ADDED_COLUMNS):
                if _unquote(row["Name"]) in fmt.SCAN_GROUPS:
                    self.problem(at, "tên nhóm khai thêm trùng nhóm có sẵn")
                self.command(at, row["Command"])
                self.report(at, row["Report"], (".sarif", ".json"), True)

    def catalogue(self, name: str, line: int, blocks: List[Block]) -> None:
        if self.word(blocks) == "default":
            return
        self.table(name, blocks, fmt.CATALOGUE_COLUMNS, words=("default",))

    def rules(self, name: str, line: int, blocks: List[Block]) -> None:
        for at, row in self.table(name, blocks, fmt.RULE_COLUMNS):
            self.command(at, row["Command"])

    def conventions(self, name: str, line: int, blocks: List[Block]) -> None:
        """Free text."""

    def stage_documents(self, name: str, line: int, blocks: List[Block]) -> None:
        rows = self.table(name, blocks, fmt.DOCUMENT_COLUMNS)
        stages = load_contract().stage_ids() if rows else []
        for at, row in rows:
            stage, path = _unquote(row["Stage"]), _unquote(row["Path"])
            if not _BLANK_LEFT.search(stage) and stage not in stages:
                self.problem(at, "`Stage` phải là một trong %s" % ", ".join("`%s`" % s for s in stages))
            if not _BLANK_LEFT.search(path) and _bad_pattern(path):
                self.problem(at, "`Path` phải là đường dẫn tính từ gốc repo, dùng `/`, không có `..`")

    def extra_sources(self, name: str, line: int, blocks: List[Block]) -> None:
        self.table(name, blocks, fmt.SOURCE_COLUMNS)

    def runbook(self, name: str, line: int, blocks: List[Block]) -> None:
        self.table(name, blocks, fmt.RUNBOOK_COLUMNS)

    def signature(self, name: str, line: int, blocks: List[Block]) -> None:
        if self.word(blocks) == "default":
            return
        found, rest = self.fields(name, blocks, ("Required",))
        if "Required" in found:
            at, value = found["Required"]
            value = _unquote(value)
            if value == "yes":
                self.signature_required = True
            elif value not in ("no", "default (%s)" % fmt.SIGNATURE_REQUIRED):
                self.problem(at, "`Required` phải là `yes`, `no` hoặc `default (no)`")
        if rest:
            self.table(name, rest, fmt.KEY_COLUMNS)


def _unseen(text: str) -> List[Problem]:
    """Characters a terminal acts on or does not show: what a person reads would not be what there is."""
    problems = []
    for number, line in enumerate(text.split("\n"), start=1):
        bad = sorted({c for c in line if c != "\t" and unicodedata.category(c) in ("Cc", "Cf", "Cs", "Co", "Zl", "Zp")})
        if bad:
            codes = ", ".join("U+%04X" % ord(c) for c in bad)
            problems.append(Problem(PATH, number, "có ký tự điều khiển hay ký tự không hiện ra (%s); bỏ nó đi" % codes))
    return problems


def parse_declaration(text: str) -> Tuple[Optional[Declaration], List[Problem]]:
    """The declaration in `text`, or None and every problem of it.

    A text holding a secret gets only that said, so that no message quotes it. Raises Refused for an
    engine version other than this one and for a required signature.
    """
    text = normalise_str(text)
    secrets = [Problem(PATH, h.line, "có secret (%s); bỏ nó ra" % h.kind) for h in scan_secrets(text)]
    if secrets:
        return None, secrets
    unseen = _unseen(text)
    if unseen:
        return None, unseen
    doc, problems = parse(fmt.DECLARATION, text, PATH)
    checker = _Checker(text)
    checker.run()
    version = doc.head.get("Format")
    if version is not None and version != fmt.FORMAT and not _BLANK_LEFT.search(version):
        checker.problem(doc.head_lines["Format"], "`Format` phải là `%s`" % fmt.FORMAT)
    engine = doc.head.get("Engine")
    if engine and not _BLANK_LEFT.search(engine):
        m = _ENGINE.fullmatch(engine)
        if m is None:
            checker.problem(doc.head_lines["Engine"], "`Engine` phải là `<phiên bản> sha256:<64 chữ số hex>`")
        elif m.group(1) != __version__:
            raise Refused(
                "%s khai engine phiên bản khác phiên bản đang chạy (%s); chạy đúng bản đã khai hoặc sửa mục `Engine`"
                % (PATH, __version__)
            )
    if checker.signature_required:
        raise Refused(SIGNATURE_REFUSAL)
    found = sorted(problems + checker.problems, key=lambda p: p.line)
    if found:
        return None, found
    return (
        Declaration(
            doc,
            checker.commands,
            checker.agents,
            checker.limits,
            checker.masking,
            checker.patterns,
            checker.suppressions,
        ),
        [],
    )


# --- files ------------------------------------------------------------------------------------------


def inside(git: Git, rel: str) -> Path:
    """The path of `rel` in the worktree; Refused when a symlink stands anywhere on it."""
    path = git.root
    for part in PurePosixPath(rel).parts:
        path = path / part
        if path.is_symlink():
            raise Refused("%s là symlink; lời khai và dấu duyệt phải là file thật trong repo" % path)
    return path


def read_worktree(git: Git) -> str:
    """`aw/repo.md` of the worktree, normalised."""
    path = inside(git, PATH)
    try:
        return normalise(path.read_bytes())
    except FileNotFoundError:
        raise Refused("chưa có %s; chạy `aw init`" % PATH) from None
    except UnicodeDecodeError:
        raise Refused("%s không phải UTF-8" % PATH) from None
    except OSError as e:
        raise Refused("không đọc được %s: %s" % (PATH, e)) from e


# --- records ----------------------------------------------------------------------------------------


def _record_of(raw: bytes, name: str) -> Optional[approvals.Record]:
    """The record in a file of the approvals directory; None unless the file is named by its content."""
    try:
        text = normalise(raw)
        if name != _record_name(text):
            return None
        return approvals.Record.from_dict(json.loads(text))
    except (ValueError, RecursionError):
        return None


def _record_name(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest() + ".json"


def _records_at(git: Git, ref: str) -> Dict[str, approvals.Record]:
    found = {}
    for path in git.ls(ref, APPROVALS_DIR):
        name = path.rsplit("/", 1)[1]
        raw = git.show(ref, path)
        record = _record_of(raw, name) if raw is not None else None
        if record is not None:
            found[name] = record
    return found


def _records_in_worktree(git: Git) -> Dict[str, approvals.Record]:
    directory = inside(git, APPROVALS_DIR)
    found = {}
    if directory.is_dir():
        for path in directory.glob("*.json"):
            if path.is_symlink() or not path.is_file():
                continue
            try:
                record = _record_of(path.read_bytes(), path.name)
            except OSError:
                continue
            if record is not None:
                found[path.name] = record
    return found


def _in_order(records: Dict[str, approvals.Record]) -> List[approvals.Record]:
    return [records[name] for name in sorted(records, key=lambda n: (records[n].at, n))]


def unapproved(doc: Doc, records: Sequence[approvals.Record]) -> List[str]:
    """The parts of `doc` with no approving record for their present content, in file order."""
    out = []
    for part in [HEAD, *doc.order]:
        found = approvals.valid(records, TARGET + part, doc.parts[part])
        if found is None or found.kind not in _APPROVING:
            out.append(part)
    return out


# --- loading ----------------------------------------------------------------------------------------


@dataclass
class Loaded:
    """`at_base` false: the base has no declaration, so every part of it counts as touched (INV-014)."""

    declaration: Declaration
    unapproved_parts: List[str]
    at_base: bool = True
    commit: str = ""  # the commit the declaration was read at


def _decoded(raw: bytes, commit: str) -> str:
    try:
        return normalise(raw)
    except UnicodeDecodeError:
        raise Refused("%s ở %s không phải UTF-8" % (PATH, commit[:12])) from None


def _checked(text: str, commit: str) -> Declaration:
    declaration, problems = parse_declaration(text)
    if declaration is None:
        raise Refused(
            "%s ở %s không dùng được:\n%s" % (PATH, commit[:12], "\n".join(str(p) for p in problems))
        )
    return declaration


def load_at(git: Git, base: Optional[str], refs: Sequence[str]) -> Loaded:
    """The declaration the rules read (spec SP3c §5.5).

    The one at `base`, with the parts that have no record. If `base` has none (or there is no base),
    the newest fully approved one in the history of `refs`. Records are gathered from `base`, `refs`
    and the worktree. Raises Refused when there is no usable declaration.
    """
    commit: Optional[str] = None
    if base is not None:
        commit = git.head(base)
        if commit is None:
            raise Refused("không có commit nào ở điểm xuất phát `%s`" % base)
    tips = [tip for tip in (git.head(ref) for ref in refs) if tip is not None]
    records: Dict[str, approvals.Record] = {}
    for ref in dict.fromkeys(([commit] if commit else []) + tips):
        records.update(_records_at(git, ref))
    records.update(_records_in_worktree(git))
    ordered = _in_order(records)

    if commit is not None:
        raw = git.show(commit, PATH)
        if raw is not None:
            declaration = _checked(_decoded(raw, commit), commit)
            return Loaded(declaration, unapproved(declaration.job, ordered), True, commit)
    if tips:
        log = git.run("log", "--format=%H", "--date-order", "--full-history", *tips, "--", ":(top,literal)" + PATH)
        for older in log.split():
            raw = git.show(older, PATH)
            if raw is None:
                continue
            try:
                text = normalise(raw)
            except UnicodeDecodeError:
                continue
            if unapproved(parse(fmt.DECLARATION, text, PATH)[0], ordered):
                continue
            # the newest approved one is the one: if it cannot be used, no older one takes its place
            return Loaded(_checked(text, older), [], False, older)
    raise Refused(
        "không có lời khai ở điểm xuất phát và không có bản nào đã duyệt trong lịch sử; "
        "cài bằng `aw init`, rồi người chạy `aw approve declaration` và merge"
    )


# --- approving --------------------------------------------------------------------------------------


def _applied(declaration: Declaration, part: str) -> List[str]:
    """The values in force that the text of `part` does not spell out."""
    if part == "Limits":
        return ["%s: %s" % (name, declaration.limit(name)) for name in fmt.LIMITS]
    if part == "Inline suppressions":
        return ["`%s`" % p for p in declaration.inline_suppressions()]
    if part == "PII masking":
        on, patterns = declaration.masking()
        lines = ["che: %s" % ("bật" if on else "tắt")]
        if "default" in patterns:
            lines += ["bộ mặc định: %s" % p for p in fmt.PII_PATTERNS]
        return lines
    body = declaration.job.sections[part].body if part in declaration.job.sections else ""
    if _unquote(body) == "default":
        if part == "Security scans":
            return ["không tắt nhóm nào, không thêm nhóm nào, kiểm danh tiếng phụ thuộc bật"]
        if part == "Security catalogue":
            return ["%s: %s" % row for row in fmt.SECURITY_CATALOGUE]
        if part == "Signature":
            return ["Required: %s" % fmt.SIGNATURE_REQUIRED]
    return []


def approve(console: Console, git: Git) -> str:
    """`aw approve declaration`: show what needs the person's word, stamp it, commit it with the file.

    Shown and stamped: every part with no record committed at HEAD (a record only lying in the
    worktree does not count here: the person has not seen it being made), and every part this commit
    would change, approved before or not. Returns what to tell the person.
    """
    require_human(console)
    text = read_worktree(git)
    declaration, problems = parse_declaration(text)
    if declaration is None:
        raise Refused("%s chưa duyệt được:\n%s" % (PATH, "\n".join(str(p) for p in problems)))
    approvals.identity(git)
    doc = declaration.job
    directory = inside(git, APPROVALS_DIR)
    missing = set(unapproved(doc, _in_order(_records_at(git, "HEAD"))))
    old = git.show("HEAD", PATH)
    before: Dict[str, str] = {}
    if old is not None:
        before = parse(fmt.DECLARATION, old.decode("utf-8", "replace"), PATH)[0].parts
    pending = [p for p in [HEAD, *doc.order] if p in missing or before.get(p) != doc.parts[p]]
    if not pending:
        return "mọi phần của %s đã có dấu được commit; không có gì để duyệt" % PATH

    for part in pending:
        why = "chưa có dấu" if part in missing else "đổi so với bản đã commit"
        console.write("\n===== phần `%s` (%s) %s" % (part, why, doc.parts[part]))
        console.write(doc.text(part))
        applied = _applied(declaration, part)
        if applied:
            console.write("--- giá trị đang áp:\n" + "\n".join("  " + line for line in applied))
    console.write("\nDuyệt %d phần: %s" % (len(pending), ", ".join(pending)))
    by = approvals.confirm(console, git)
    if read_worktree(git) != text:
        raise Refused("%s đã đổi trong lúc bạn đọc; chưa ghi gì, chạy lại lệnh" % PATH)

    files: Dict[str, str] = {}
    for part in pending:
        record = approvals.record("approve", TARGET + part, doc.parts[part], by)
        content = approvals.text_of(record)
        files[APPROVALS_DIR + "/" + _record_name(content)] = content
    made = [d for d in (directory, directory.parent, directory.parent.parent, directory.parent.parent.parent) if not d.exists()]
    written: List[Path] = []
    try:
        for rel, content in files.items():
            path = inside(git, rel)
            if not path.exists():
                write_atomic(path, content)
                written.append(path)
        commit = git.commit([PATH, *files], "aw: duyệt lời khai")
    except BaseException as e:
        for path in written:
            try:
                path.unlink()
            except OSError:
                pass
        for d in made:
            try:
                d.rmdir()
            except OSError:
                pass
        if isinstance(e, (OSError, GitError)):
            raise Refused("không ghi được dấu, repo giữ như cũ: %s" % e) from e
        raise
    return "đã ghi %d dấu và commit %s" % (len(files), commit[:12])


# --- trial run --------------------------------------------------------------------------------------


def pattern_regex(pattern: str) -> Pattern[str]:
    """A path pattern: `*` stays within one directory, `**` crosses directories (spec SP3a)."""
    out = []
    for token in re.split(r"(\*\*/|\*\*|\*)", pattern):
        if token == "**/":
            out.append("(?:.*/)?")
        elif token == "**":
            out.append(".*")
        elif token == "*":
            out.append("[^/]*")
        else:
            out.append(re.escape(token))
    return re.compile("".join(out), re.DOTALL)


def _matching(root: Path, pattern: str) -> List[Path]:
    """The files under `root` that match, symlinked directories not entered."""
    wanted = pattern_regex(pattern)
    found = []
    for directory, names, files in os.walk(root):
        names[:] = [n for n in names if n != ".git"]
        for name in files:
            path = Path(directory) / name
            if wanted.fullmatch(path.relative_to(root).as_posix()):
                found.append(path)
    return sorted(found)


def find_program(root: Path, name: str) -> Optional[str]:
    """The file to run for `name`: a path is taken from `root`; a bare name from the absolute entries of
    PATH only, never from the current directory."""
    suffixes = [""]
    if os.name == "nt":
        suffixes += [s for s in os.environ.get("PATHEXT", ".EXE;.BAT;.CMD").split(os.pathsep) if s]
    if "/" in name or os.sep in name:
        candidates = [os.path.join(str(root), name)]
    else:
        entries = os.environ.get("PATH", os.defpath).split(os.pathsep)
        candidates = [os.path.join(e, name) for e in entries if os.path.isabs(e)]
    for candidate in candidates:
        for suffix in suffixes:
            path = candidate + suffix
            if os.path.isfile(path) and os.access(path, os.X_OK):
                return path
    return None


def _try(git: Git, command: Command, timeout: float) -> Optional[str]:
    """Run one command; what went wrong, or None."""
    argv = split_command(command.argv_text)
    if command.report is not None:
        tracked = set(git.run("ls-files", "-z").split("\0"))
        stale = _matching(git.root, command.report)
        if any(old.relative_to(git.root).as_posix() in tracked for old in stale):
            return "`Report` khớp một file git đang theo dõi; máy không xoá nó"
        for old in stale:
            try:
                old.unlink()
            except OSError as e:
                return "không xoá được báo cáo cũ: %s" % e
    program = find_program(git.root, argv[0])
    if program is None:
        return "không tìm thấy chương trình của lệnh"
    try:
        proc = subprocess.run(
            [program, *argv[1:]],
            cwd=str(git.root),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,  # the output of a command may hold secrets
            stderr=subprocess.DEVNULL,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return "chạy quá %d giây" % timeout
    except OSError as e:
        return "không chạy được: %s" % e.strerror
    if proc.returncode != 0:
        return "mã thoát %d; chạy lệnh đó bằng tay để xem lỗi" % proc.returncode
    if command.report is None:
        return None
    reports = _matching(git.root, command.report)
    if not reports:
        return "lệnh chạy xong mà không có báo cáo ở `Report`"
    for report in reports:
        try:
            tag = ElementTree.parse(str(report)).getroot().tag
        except (OSError, ElementTree.ParseError):
            return "báo cáo không đọc được dạng XML"
        if tag not in ("testsuite", "testsuites"):
            return "báo cáo không phải JUnit XML"
    return None


def trial(console: Console, git: Git, declaration: Declaration, timeout: float = TIMEOUT) -> bool:
    """`declaration check --run`: run the `test` and `e2e` commands once the person says so.

    They come from a file nobody may have approved yet, hence the person.
    """
    require_human(console)
    chosen = [c for stage in ("implement", "verify") for c in declaration.commands(stage) if c.kind in ("test", "e2e")]
    console.write("Sẽ chạy ở %s (báo cáo cũ khớp `Report` bị xoá trước):" % git.root)
    for command in chosen:
        console.write("  [%s] %s    (Report: %s)" % (command.kind, command.argv_text, command.report or "none"))
    if console.ask(RUN_PROMPT) != "yes":
        raise Refused("không chạy lệnh nào: câu trả lời không phải `yes`")
    passed = True
    for command in chosen:
        wrong = _try(git, command, timeout)
        passed = passed and wrong is None
        console.write("  [%s] %s: %s" % (command.kind, command.argv_text, wrong or "đạt"))
    return passed
