"""The repo's declaration `aw/repo.md`: read it, check it, find the approved one, approve it (spec SP3c §5).

Each part (the head and every `##` section) is approved on its own, by a record that binds to the
digest of the part's text, and of the engine's defaults where the part uses them (`part_digests`).
Only committed records count, and for each part only the newest one (D-093). Rules read the
declaration of the base commit only (`INV-014`).

What the person is shown is the text whose digest is stamped, from one read of the file. Characters a
terminal acts on or does not show are refused, and machine-read values are printable ASCII, so that
the text shown is the text there is.
"""

from __future__ import annotations

import copy
import hashlib
import json
import os
import re
import shlex
import subprocess
import unicodedata
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path, PurePosixPath
from typing import Callable, Dict, List, Mapping, Optional, Pattern, Sequence, Set, Tuple
from xml.etree import ElementTree

from aw import __version__, approvals, enginepin
from aw.console import Console, Refused, require_human
from aw.contract import load_contract
from aw.formats import declaration as fmt
from aw.formats.read import HEAD, TODO, Doc, Problem, parse
from aw.git import Git, GitError
from aw.markdown import Block, Heading, ListItem, Paragraph, Table, lex_blocks
from aw.secrets import default_pii_expressions, scan_secrets
from aw.state import write_atomic
from aw.text import digest, normalise, normalise_str

PATH = fmt.PATH
APPROVALS_DIR = "docs/aw/repo/approvals"
TARGET = "declaration:"
SIGNATURE_REFUSAL = "chữ ký chưa làm, thuộc lát SP4d"
RUN_PROMPT = "Gõ yes để chạy các lệnh trên: "
TIMEOUT = 600  # seconds for one command of a trial run
_APPROVING = ("approve", "confirm")

_ENGINE = re.compile(r"(\S+) sha256:([0-9a-f]{64})")
_FIELD = re.compile(r"([A-Z][A-Za-z0-9 -]*?):(?:[ \t]+(.*))?")
_BLANK_LEFT = re.compile(r"\bTODO\b")
# one code span and nothing else: its closing run is the first run of the opening length
_CODE = re.compile(r"(`+)(?!`)((?:(?!(?<!`)\1(?!`)).)+)(?<!`)\1")
_PRINTABLE = re.compile(r"[ -~]*")
_NOT_IN_PATTERNS = "[]?{"
# the built-in expressions `mask_pii` applies for `default`
PII_EXPRESSIONS: Tuple[str, ...] = default_pii_expressions()
# Default_Ignorable_Code_Point of Unicode (DerivedCoreProperties.txt); shown as nothing
_IGNORABLE = (
    (0x00AD, 0x00AD), (0x034F, 0x034F), (0x061C, 0x061C), (0x115F, 0x1160), (0x17B4, 0x17B5),
    (0x180B, 0x180F), (0x200B, 0x200F), (0x202A, 0x202E), (0x2060, 0x206F), (0x3164, 0x3164),
    (0xFE00, 0xFE0F), (0xFEFF, 0xFEFF), (0xFFA0, 0xFFA0), (0xFFF0, 0xFFF8), (0x1BCA0, 0x1BCA3),
    (0x1D173, 0x1D17A), (0xE0000, 0xE0FFF),
)  # fmt: skip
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
    _disabled: Dict[str, str] = field(default_factory=dict)  # group -> reason
    _added: List[Tuple[str, str, str]] = field(default_factory=list)  # name, command, report
    _reputation: bool = True
    _rules: List[Tuple[str, str, str]] = field(default_factory=list)  # name, rule, command
    _group_commands: Dict[str, Command] = field(default_factory=dict)
    _dep_commands: Dict[str, Command] = field(default_factory=dict)
    _agent_tools: List[Tuple[str, str]] = field(default_factory=list)  # stage or `all`, tool pattern
    _extra_sources: List[str] = field(default_factory=list)  # `Where` of each row
    _setup: List[Command] = field(default_factory=list)
    _open: Optional[str] = None  # `Open` of `Pull request`
    _merge: Optional[str] = None  # `Merge` of it

    def commands(self, stage: str) -> List[Command]:
        return [c for c in self._commands if c.stage == stage]

    def setup(self) -> List[Command]:
        """What prepares a tree the engine made, in order (`aw.treesetup`)."""
        return list(self._setup)

    @property
    def judge(self) -> Optional[str]:
        return self._agents.get("Judge")

    @property
    def judge_isolated(self) -> Optional[str]:
        return self._agents.get("Judge isolated")

    @property
    def review(self) -> Optional[str]:
        return self._agents.get("Review")

    def pull_request(self) -> Optional[str]:
        """The command that opens the pull request of a work (`aw.publish`), if one is declared."""
        return self._open

    def merge(self) -> Optional[str]:
        """How the engine merges in the command of the person (`aw.merging`): `git`, a command, or None: they merge."""
        return self._merge

    def agent_tools(self, stage: str) -> List[str]:
        """The tool patterns `## Agent tools` opens for `stage` (rows for `stage` or `all`)."""
        return [tool for at, tool in self._agent_tools if at in (stage, "all")]

    def extra_sources(self) -> List[str]:
        """`Where` of each row of `## Extra sources`, as declared."""
        return list(self._extra_sources)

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

    def knowledge_documents(self) -> List[str]:
        return list(self._patterns.get("Knowledge documents", []))

    def disabled_groups(self) -> Dict[str, str]:
        """The scan groups the declaration turns off, each with its reason; `default` turns none off."""
        return dict(self._disabled)

    def added_groups(self) -> List[Tuple[str, str, str]]:
        """The scan groups it adds: (name, command, report)."""
        return list(self._added)

    def group_commands(self) -> Dict[str, Command]:
        """The command of each scan group that has one (`sast`, `sca`, `iac`, `container`)."""
        return dict(self._group_commands)

    def signals_command(self) -> Optional[Command]:
        """The command that lists the signals of a release (`operate`), if one is declared."""
        found = [c for c in self._commands if c.stage == "operate" and c.kind == "signals"]
        return found[0] if found else None

    def release_command(self) -> Optional[Command]:
        """The command that tells the result of a release (`deploy`), if one is declared."""
        found = [c for c in self._commands if c.stage == "deploy" and c.kind == "release"]
        return found[0] if found else None

    def dependency_commands(self) -> Dict[str, Command]:
        """The `list` and `check` commands of the dependency reputation check, those declared."""
        return dict(self._dep_commands)

    def reputation(self) -> bool:
        """Whether the dependency reputation check is on."""
        return self._reputation

    def rules(self) -> List[Tuple[str, str, str]]:
        """The machine rules of the repo: (name, what must hold, command)."""
        return list(self._rules)

    def inline_suppressions(self) -> List[str]:
        """The regular expressions that apply, the default set spelled out."""
        return list(self._suppressions)

    @property
    def engine(self) -> str:
        return self.job.head["Engine"]


# --- checking --------------------------------------------------------------------------------------


def _unquote(value: str) -> str:
    """`value` without the backticks around it when it is exactly one code span; else as written."""
    m = _CODE.fullmatch(value.strip())
    return m.group(2).strip() if m else value.strip()


def _several(raw: str) -> bool:
    """Backticks that do not make the one code span around the whole value."""
    return "`" in raw and _CODE.fullmatch(raw.strip()) is None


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
        or "`" in pattern
        or any(c in pattern for c in _NOT_IN_PATTERNS)
        or any(part in ("", ".", "..") or part.lower() == ".git" for part in pattern.rstrip("/").split("/"))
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
        self.disabled: Dict[str, str] = {}
        self.added: List[Tuple[str, str, str]] = []
        self.reputation = True
        self.rule_rows: List[Tuple[str, str, str]] = []
        self.group_cmds: Dict[str, Command] = {}
        self.dep_cmds: Dict[str, Command] = {}
        self.tools: List[Tuple[str, str]] = []
        self.sources: List[str] = []
        self.setup: List[Command] = []
        self.open: Optional[str] = None
        self.merge: Optional[str] = None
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

    def ascii(self, line: int, value: str) -> bool:
        """A value the machine reads must be printable ASCII, so that what it reads is what is seen."""
        if _PRINTABLE.fullmatch(value):
            return True
        codes = ", ".join(sorted({"U+%04X" % ord(c) for c in value if not " " <= c <= "~"}))
        self.problem(line, "giá trị máy đọc chỉ được gồm ký tự ASCII in được (có %s)" % codes)
        return False

    def run(self) -> None:
        checks: Dict[str, Callable[[str, int, List[Block]], None]] = {
            "Production code": self.path_list,
            "Sensitive code": self.path_list,
            "Fence files": self.path_list,
            "Commands": self.command_table,
            "Worktree setup": self.worktree_setup,
            "Agent commands": self.agent_commands,
            "Pull request": self.pull_request,
            "Agent tools": self.agent_tools,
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

    def fields(
        self, name: str, blocks: Sequence[Block], names: Sequence[str], optional: Sequence[str] = ()
    ) -> Tuple[Dict[str, Tuple[int, str]], List[Block]]:
        """The `- Name: value` items that open `blocks`, each of `names` once; and the blocks after them."""
        found: Dict[str, Tuple[int, str]] = {}
        refused: Set[str] = set()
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
                value = (m.group(2) or "").strip()
                # after `off` comes a reason in free words
                if not (field in ("Masking", "Dependency reputation") and _OFF.fullmatch(_unquote(value))):
                    if not _BLANK_LEFT.search(value) and not self.ascii(block.line, value):
                        refused.add(field)
                        continue
                found[field] = (block.line, value)
        line = self.sections[name][0]
        for field in names:
            if field in refused or (field in optional and field not in found):
                continue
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
        if _BLANK_LEFT.search(command) or not self.ascii(line, command):
            return None
        if _several(value):
            self.problem(line, "mỗi ô một lệnh: cả lệnh nằm trong đúng một cặp backtick, hoặc không có backtick")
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
        if _BLANK_LEFT.search(report) or not self.ascii(line, report):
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
            if not self.ascii(at, pattern):
                continue
            if _bad_pattern(pattern):
                self.problem(
                    at,
                    "`## %s`: mỗi dòng một mẫu đường dẫn tính từ gốc repo, dùng `/`, `*`, `**`; không có `..`, "
                    "`.git`, `[`, `]`, `?`, `{`" % name,
                )
            else:
                self.patterns.setdefault(name, []).append(pattern)

    def command_table(self, name: str, line: int, blocks: List[Block]) -> None:
        kinds: Set[str] = set()
        before = len(self.problems)
        for at, row in self.table(name, blocks, fmt.COMMAND_COLUMNS, words=()):
            stage, kind = _unquote(row["Stage"]), _unquote(row["Kind"])
            kinds.add(kind)
            if not (self.ascii(at, stage) and self.ascii(at, kind)):
                continue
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
            if kind == "release" and any(c.kind == kind for c in self.commands):
                self.problem(at, "`## Commands`: tối đa một lệnh `release`")
                continue
            if command is not None:
                self.commands.append(Command(stage, kind, command, report))
        if len(self.problems) == before:
            for kind in fmt.REQUIRED_KINDS:
                if kind not in kinds:
                    self.problem(line, "`## Commands`: phải có ít nhất một lệnh `%s`" % kind)

    def worktree_setup(self, name: str, line: int, blocks: List[Block]) -> None:
        if self.word(blocks) == "none":
            return
        for at, value in self.items(name, blocks):
            command = self.command(at, value)
            if command is not None:
                self.setup.append(Command("implement", "setup", command, None))

    def agent_commands(self, name: str, line: int, blocks: List[Block]) -> None:
        if self.word(blocks) == "none":
            return
        found, rest = self.fields(name, blocks, fmt.AGENT_COMMANDS)
        self.extra(name, rest)
        for field, (at, value) in found.items():
            if _unquote(value) != "none":
                self.agents[field] = self.command(at, value)

    def pull_request(self, name: str, line: int, blocks: List[Block]) -> None:
        if self.word(blocks) == "none":
            return
        found, rest = self.fields(name, blocks, fmt.PULL_REQUEST, fmt.OPTIONAL_PULL_REQUEST)
        self.extra(name, rest)
        if "Open" in found and _unquote(found["Open"][1]) != "none":
            self.open = self.command(*found["Open"])
        if "Merge" in found and _unquote(found["Merge"][1]) != "none":
            at, value = found["Merge"]
            self.merge = fmt.MERGE_WITH_GIT if _unquote(value) == fmt.MERGE_WITH_GIT else self.command(at, value)

    def agent_tools(self, name: str, line: int, blocks: List[Block]) -> None:
        stages = ["all", *load_contract().stage_ids()]
        for at, row in self.table(name, blocks, fmt.AGENT_TOOL_COLUMNS):
            stage, tool = _unquote(row["Stage"]), _unquote(row["Tool"])
            if not (self.ascii(at, stage) and self.ascii(at, tool)):
                continue
            if stage not in stages:
                self.problem(at, "`## %s`: `Stage` phải là `all` hay một trong %s" % (name, ", ".join("`%s`" % s for s in stages[1:])))
            elif not tool.strip() or any(c.isspace() for c in tool) or "*" in tool[:-1]:
                self.problem(at, "`## %s`: `Tool` là một tên tool, được thêm `*` ở cuối" % name)
            else:
                self.tools.append((stage, tool))

    def extra(self, name: str, rest: Sequence[Block]) -> None:
        if rest:
            self.problem(rest[0].line, "`## %s`: nội dung lạ" % name)

    def limit_fields(self, name: str, line: int, blocks: List[Block]) -> None:
        found, rest = self.fields(name, blocks, tuple(fmt.LIMITS), fmt.OPTIONAL_LIMITS)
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
        if not self.ascii(line, pattern):
            return None
        if _several(value):
            self.problem(line, "`## %s`: mỗi dòng một biểu thức, trong đúng một cặp backtick hoặc không backtick" % name)
            return None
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
            self.reputation = self.switch(at, "Dependency reputation", value, fmt.DEPENDENCY_REPUTATION)
        parts: Dict[str, List[Block]] = {}
        current: Optional[List[Block]] = None
        for block in rest:
            if isinstance(block, Heading):
                if block.text not in ("Disabled groups", "Added groups", "Group commands", "Dependency commands") or block.text in parts:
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
                if not self.ascii(at, _unquote(row["Group"])):
                    continue
                if not _BLANK_LEFT.search(row["Group"]) and _unquote(row["Group"]) not in fmt.SCAN_GROUPS:
                    groups = ", ".join("`%s`" % g for g in fmt.SCAN_GROUPS)
                    self.problem(at, "chỉ tắt được nhóm %s" % groups)
                else:
                    self.disabled[_unquote(row["Group"])] = row["Reason"]
        if parts.get("Added groups"):
            for at, row in self.table(name, parts["Added groups"], fmt.ADDED_COLUMNS):
                self.ascii(at, _unquote(row["Name"]))
                if _unquote(row["Name"]) in fmt.SCAN_GROUPS:
                    self.problem(at, "tên nhóm khai thêm trùng nhóm có sẵn")
                self.command(at, row["Command"])
                self.report(at, row["Report"], (".sarif", ".json"), True)
                self.added.append((_unquote(row["Name"]), _unquote(row["Command"]), _unquote(row["Report"])))
        self.scan_commands("Group commands", parts, fmt.GROUP_COLUMNS, "Group", fmt.GROUP_COMMAND_NAMES, "scan", (".sarif", ".json"), self.group_cmds)
        self.scan_commands("Dependency commands", parts, fmt.DEP_COLUMNS, "Role", fmt.DEP_ROLES, "deps", (".json",), self.dep_cmds)

    def scan_commands(
        self, title: str, parts: Dict[str, List[Block]], columns: Tuple[str, ...], key: str, names: Tuple[str, ...],
        kind: str, endings: Tuple[str, ...], into: Dict[str, Command],
    ) -> None:
        """An optional table of `Security scans`: one command and one report per name, or `none`."""
        if not parts.get(title):
            return
        for at, row in self.table("Security scans", parts[title], columns):
            name = _unquote(row[key])
            if not self.ascii(at, name):
                continue
            if not _BLANK_LEFT.search(row[key]) and name not in names:
                self.problem(at, "`%s`: `%s` phải là một trong %s" % (title, key, ", ".join("`%s`" % n for n in names)))
                continue
            if name in into:
                self.problem(at, "`%s`: `%s` lặp lại" % (title, name))
                continue
            command = self.command(at, row["Command"])
            report = self.report(at, row["Report"], endings, True)
            if command is not None and command != "none" and report is not None:
                into[name] = Command("implement", kind, command, report)

    def catalogue(self, name: str, line: int, blocks: List[Block]) -> None:
        if self.word(blocks) == "default":
            return
        self.table(name, blocks, fmt.CATALOGUE_COLUMNS, words=("default",))

    def rules(self, name: str, line: int, blocks: List[Block]) -> None:
        for at, row in self.table(name, blocks, fmt.RULE_COLUMNS):
            self.ascii(at, _unquote(row["Name"]))
            self.command(at, row["Command"])
            self.rule_rows.append((_unquote(row["Name"]), row["Rule"], _unquote(row["Command"])))

    def conventions(self, name: str, line: int, blocks: List[Block]) -> None:
        """Free text."""

    def stage_documents(self, name: str, line: int, blocks: List[Block]) -> None:
        rows = self.table(name, blocks, fmt.DOCUMENT_COLUMNS)
        stages = load_contract().stage_ids() if rows else []
        for at, row in rows:
            stage, path = _unquote(row["Stage"]), _unquote(row["Path"])
            if not (self.ascii(at, stage) and self.ascii(at, path)):
                continue
            if not _BLANK_LEFT.search(stage) and stage not in stages:
                self.problem(at, "`Stage` phải là một trong %s" % ", ".join("`%s`" % s for s in stages))
            if not _BLANK_LEFT.search(path) and _bad_pattern(path):
                self.problem(at, "`Path` phải là đường dẫn tính từ gốc repo, dùng `/`, không có `..`")

    def extra_sources(self, name: str, line: int, blocks: List[Block]) -> None:
        for _, row in self.table(name, blocks, fmt.SOURCE_COLUMNS):
            self.sources.append(_unquote(row["Where"]))

    def runbook(self, name: str, line: int, blocks: List[Block]) -> None:
        for at, row in self.table(name, blocks, fmt.RUNBOOK_COLUMNS):
            self.command(at, row["Command"])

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
            for at, row in self.table(name, rest, fmt.KEY_COLUMNS):
                self.ascii(at, row["Email"])
                self.ascii(at, row["Public key"])


def _hidden(char: str) -> bool:
    """A terminal acts on `char`, shows nothing or a blank for it, strikes through what is before it,
    or lays the text around it out from right to left."""
    if char in ("\t", " "):
        return False
    code = ord(char)
    return (
        unicodedata.category(char) in ("Cc", "Cf", "Cs", "Co", "Zl", "Zp", "Zs")
        or any(low <= code <= high for low, high in _IGNORABLE)
        or code == 0x2800  # the empty Braille pattern
        or unicodedata.combining(char) == 1  # overlays
        or unicodedata.bidirectional(char) in ("R", "AL")
    )


def _unseen(text: str) -> List[Problem]:
    """What a person reads would not be what there is."""
    problems = []
    for number, line in enumerate(text.split("\n"), start=1):
        bad = sorted({c for c in line if _hidden(c)})
        if bad:
            codes = ", ".join("U+%04X" % ord(c) for c in bad)
            said = "có ký tự điều khiển, vô hình, khoảng trắng lạ hay chữ viết phải sang trái (%s); bỏ nó đi" % codes
            problems.append(Problem(PATH, number, said))
    return problems


def parse_declaration(text: str, check_engine: bool = True) -> Tuple[Optional[Declaration], List[Problem]]:
    """The declaration in `text`, or None and every problem of it.

    A text holding a secret gets only that said, so that no message quotes it. Raises Refused for an
    engine version other than this one and for a required signature. With `check_engine` False the engine
    is not compared at all (D-185: the declaration of the starting commit, read for a work whose change is
    already on the target); every other check stands.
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
    for name, value in doc.head.items():
        if not _BLANK_LEFT.search(value):
            checker.ascii(doc.head_lines[name], value)
    if engine and not _BLANK_LEFT.search(engine):
        m = _ENGINE.fullmatch(engine)
        if m is None:
            checker.problem(doc.head_lines["Engine"], "`Engine` phải là `<phiên bản> sha256:<64 chữ số hex>`")
        elif check_engine and m.group(1) != __version__:
            raise Refused(
                "%s khai engine phiên bản khác phiên bản đang chạy (%s); chạy đúng bản đã khai hoặc sửa mục `Engine`"
                % (PATH, __version__)
            )
        elif check_engine:
            enginepin.check_pin(m.group(2))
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
            checker.disabled,
            checker.added,
            checker.reputation,
            checker.rule_rows,
            checker.group_cmds,
            checker.dep_cmds,
            checker.tools,
            checker.sources,
            checker.setup,
            checker.open,
            checker.merge,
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


def record_of(raw: bytes, name: str) -> Optional[approvals.Record]:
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


# directory id -> the records in it: a directory's content is fixed by its id, so this never goes stale
_RECORDS: Dict[str, List[approvals.Record]] = {}


def _records_at(git: Git, ref: str) -> List[approvals.Record]:
    """The records committed at `ref`."""
    commit = git.head(ref)
    directory = git.tree(commit, APPROVALS_DIR) if commit is not None else None
    if commit is None or directory is None:
        return []
    if directory not in _RECORDS:
        found = []
        for path in git.ls(commit, APPROVALS_DIR):
            raw = git.show(commit, path)
            record = record_of(raw, path.rsplit("/", 1)[1]) if raw is not None else None
            if record is not None:
                found.append(record)
        _RECORDS[directory] = found
    return [copy.deepcopy(r) for r in _RECORDS[directory]]


def _newest(records: Sequence[approvals.Record]) -> Dict[str, approvals.Record]:
    """Target -> the record that is newest by `at`. None for a target whose newest records disagree.

    A record whose time cannot be read is not newer than any, and does not count.
    """
    latest: Dict[str, Tuple[datetime, List[approvals.Record]]] = {}
    for record in records:
        at = approvals.moment(record.at)
        if at is None:
            continue
        known = latest.get(record.target)
        if known is None or at > known[0]:
            latest[record.target] = (at, [record])
        elif at == known[0]:
            known[1].append(record)
    return {
        target: found[0]
        for target, (_, found) in latest.items()
        if len({(r.digest, r.kind) for r in found}) == 1
    }


def current_records(
    tree: Sequence[approvals.Record], others: Sequence[approvals.Record] = ()
) -> Dict[str, approvals.Record]:
    """The record in force for each target, judging a commit (spec SP3c §5.5).

    `tree`: the records committed in that commit; the newest one of a target is the only one that
    counts. `others`: records committed elsewhere; they count only for targets `tree` says nothing of.
    """
    named = {record.target for record in tree}
    return {**_newest([r for r in others if r.target not in named]), **_newest(tree)}


# --- digests ----------------------------------------------------------------------------------------


def _says_default(text: str) -> List[str]:
    """The field names (or "" for the whole part or a list item) where the part `text` says `default`."""
    found = []
    for block in lex_blocks(text)[0]:
        if isinstance(block, Paragraph) and _unquote(block.text) == "default":
            found.append("")
        elif isinstance(block, ListItem):
            m = _FIELD.fullmatch(block.text)
            if _unquote(block.text) == "default":
                found.append("")
            elif m is not None and _unquote(m.group(2) or "").startswith("default"):
                found.append(m.group(1))
    return found


def _defaults(part: str, used: Sequence[str]) -> object:
    """The engine's values that `default` stands for in `part`, in a fixed form."""
    if part == "Limits":
        return {name: value for name, value in fmt.LIMITS.items() if name in used or "" in used}
    if part == "Inline suppressions":
        return list(fmt.INLINE_SUPPRESSIONS)
    if part == "PII masking":
        return {"masking": fmt.MASKING, "patterns": list(fmt.PII_PATTERNS), "expressions": list(PII_EXPRESSIONS)}
    if part == "Security scans":
        return {
            "groups": list(fmt.SCAN_GROUPS),
            "disabled": [],
            "added": [],
            "dependency reputation": fmt.DEPENDENCY_REPUTATION,
        }
    if part == "Security catalogue":
        return [list(row) for row in fmt.SECURITY_CATALOGUE]
    return {"required": fmt.SIGNATURE_REQUIRED}


def part_digests(doc: Doc) -> Dict[str, str]:
    """What an approval of each part binds to: the digest of its text and, where it says `default`, of
    the engine's defaults too, so that a record no longer holds once they change (D-093).

    Every comparison of a part of a declaration goes through here.
    """
    digests = dict(doc.parts)
    for part in fmt.DEFAULTED:
        if part not in digests:
            continue
        text = normalise_str(doc.text(part))
        used = _says_default(text)
        if used:
            values = json.dumps(_defaults(part, used), sort_keys=True, ensure_ascii=False)
            digests[part] = digest(text + "\0defaults\0" + values)
    return digests


def unapproved(doc: Doc, current: Mapping[str, approvals.Record]) -> List[str]:
    """The parts of `doc` whose record in force does not approve their present content, in file order."""
    digests = part_digests(doc)
    out = []
    for part in [HEAD, *doc.order]:
        found = current.get(TARGET + part)
        if found is None or found.kind not in _APPROVING or found.digest != digests[part]:
            out.append(part)
    return out


def _base_gate_said(git: Git) -> Optional[str]:
    """D-172 finding 2: on a work branch, the gate that `aw next` applies judges the declaration AT THE
    BASE against the records committed there — a record committed on the work branch cannot fix it, so
    "nothing to approve" would leave the person stuck. When that gate would refuse, say what does."""
    here = git.run("branch", "--show-current").strip()
    if not here.startswith("aw/"):
        return None
    state = inside(git, "docs/aw/%s/state.json" % here[len("aw/"):])
    try:
        data = json.loads(state.read_bytes().decode("utf-8"))
    except (OSError, UnicodeDecodeError, ValueError):
        return None
    base = data.get("proposed_base")
    if not isinstance(base, str) or not re.fullmatch(r"[0-9a-f]{40}", base):
        return None
    try:
        loaded = load_at(git, base, ["refs/heads/" + here])
    except Refused:
        return None
    if not loaded.unapproved_parts:
        return None
    return (
        "phần %s của %s ở điểm xuất phát `%s` chưa có dấu ở đó — dấu phải commit trên nhánh đích: chạy "
        "`aw approve declaration` trên nhánh đích, rồi làm lại việc (`aw start`) hay `aw sync`"
        % (", ".join(loaded.unapproved_parts), PATH, base[:12])
    )


# --- loading ----------------------------------------------------------------------------------------


@dataclass
class Loaded:
    """`at_base` false: the base has no declaration, so every part of it counts as touched (INV-014)."""

    declaration: Declaration
    unapproved_parts: List[str]
    at_base: bool = True
    commit: str = ""  # the commit the declaration was read at

    def approved_or_raise(self) -> Declaration:
        """The declaration, for a caller that acts on it: Refused while any part is not approved."""
        if self.unapproved_parts:
            raise Refused(
                "%s ở %s còn phần chưa duyệt: %s; người chạy `aw approve declaration` rồi merge"
                % (PATH, self.commit[:12], ", ".join(self.unapproved_parts))
            )
        return self.declaration


def _decoded(raw: bytes, commit: str) -> str:
    try:
        return normalise(raw)
    except UnicodeDecodeError:
        raise Refused("%s ở %s không phải UTF-8" % (PATH, commit[:12])) from None


def _checked(text: str, commit: str, check_engine: bool = True) -> Declaration:
    declaration, problems = parse_declaration(text, check_engine)
    if declaration is None:
        raise Refused(
            "%s ở %s không dùng được:\n%s" % (PATH, commit[:12], "\n".join(str(p) for p in problems))
        )
    return declaration


def load_at(git: Git, base: Optional[str], refs: Sequence[str], check_engine: bool = True) -> Loaded:
    """The declaration the rules read (spec SP3c §5.5).

    The one at `base`, with the parts not approved. If `base` has none (or there is no base), the
    newest fully approved one in the history of `refs`. Records are those committed in the tree of the
    commit judged; for a part it has none for, those committed at `base` or `refs`. Nothing of the
    worktree or the index counts. Raises Refused when there is no usable declaration. With `check_engine`
    False the engine is not compared (D-185); the parts not approved are still listed.
    """
    commit: Optional[str] = None
    if base is not None:
        commit = git.head(base)
        if commit is None:
            raise Refused("không có commit nào ở điểm xuất phát `%s`" % base)
    tips = [tip for tip in (git.head(ref) for ref in refs) if tip is not None]
    elsewhere: List[approvals.Record] = []
    for ref in dict.fromkeys(([commit] if commit else []) + tips):
        elsewhere += _records_at(git, ref)

    if commit is not None:
        raw = git.show(commit, PATH)
        if raw is not None:
            declaration = _checked(_decoded(raw, commit), commit, check_engine)
            current = current_records(_records_at(git, commit), elsewhere)
            return Loaded(declaration, unapproved(declaration.job, current), True, commit)
    if tips:
        # commits that changed the file or its records: a record may come after the text it approves
        paths = [":(top,literal)" + PATH, ":(top,literal)" + APPROVALS_DIR]
        log = git.run("log", "--format=%H", "--date-order", "--full-history", *tips, "--", *paths)
        for older in log.split():
            raw = git.show(older, PATH)
            if raw is None:
                continue
            try:
                text = normalise(raw)
            except UnicodeDecodeError:
                continue
            current = current_records(_records_at(git, older), elsewhere)
            if unapproved(parse(fmt.DECLARATION, text, PATH)[0], current):
                continue
            # the newest approved one is the one: if it cannot be used, no older one takes its place
            return Loaded(_checked(text, older, check_engine), [], False, older)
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


@dataclass(frozen=True)
class Waiting:
    """What of the declaration of the working tree needs the person's word."""

    text: str
    declaration: Declaration
    digests: Dict[str, str]
    parts: List[str]  # in the order of the file
    missing: Set[str]  # those the records at HEAD do not approve as they are; the others only differ from HEAD


def waiting(git: Git) -> Waiting:
    """Every part that the records committed at HEAD do not approve as it is now, and every part that a commit of the
    file would change, approved before or not. Refused when the declaration does not pass its checks."""
    text = read_worktree(git)
    declaration, problems = parse_declaration(text)
    if declaration is None:
        raise Refused("%s chưa duyệt được:\n%s" % (PATH, "\n".join(str(p) for p in problems)))
    doc = declaration.job
    digests = part_digests(doc)
    missing = set(unapproved(doc, current_records(_records_at(git, "HEAD"))))
    old = git.show("HEAD", PATH)
    before: Dict[str, str] = {}
    if old is not None:
        before = part_digests(parse(fmt.DECLARATION, old.decode("utf-8", "replace"), PATH)[0])
    parts = [p for p in [HEAD, *doc.order] if p in missing or before.get(p) != digests[p]]
    return Waiting(text, declaration, digests, parts, missing)


def approve(console: Console, git: Git) -> str:
    """`aw approve declaration`: show what needs the person's word (`waiting`), stamp it, commit it with the file.
    Returns what to tell the person.
    """
    require_human(console)
    found = waiting(git)
    text, declaration, digests, pending, missing = found.text, found.declaration, found.digests, found.parts, found.missing
    doc = declaration.job
    approvals.identity(git)
    directory = inside(git, APPROVALS_DIR)
    if not pending:
        said = _base_gate_said(git)
        if said is not None:
            return said
        return "mọi phần của %s đã có dấu được commit; không có gì để duyệt" % PATH

    for part in pending:
        why = "chưa có dấu" if part in missing else "đổi so với bản đã commit"
        console.write("\n===== phần `%s` (%s) %s" % (part, why, digests[part]))
        console.write(doc.text(part))
        applied = _applied(declaration, part)
        if applied:
            console.write("--- giá trị đang áp:\n" + "\n".join("  " + line for line in applied))
    from aw import scan  # here: it reads this module

    for line in scan.undeclared(git, declaration):
        console.write("chú ý: " + line)
    console.write("\nDuyệt %d phần: %s" % (len(pending), ", ".join(pending)))
    by = approvals.confirm(console, git)
    if read_worktree(git) != text:
        raise Refused("%s đã đổi trong lúc bạn đọc; chưa ghi gì, chạy lại lệnh" % PATH)

    files: Dict[str, str] = {}
    # newer than every record of the part at HEAD, so that this one is the one in force
    newest: Dict[str, datetime] = {}
    for old in _records_at(git, "HEAD"):
        at = approvals.moment(old.at)
        if at is not None and (old.target not in newest or at > newest[old.target]):
            newest[old.target] = at
    for part in pending:
        target = TARGET + part
        record = approvals.record("approve", target, digests[part], by, after=newest.get(target))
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
    """The files under `root` that match. Not entered: symlinked directories, `.git`, and any
    directory holding a `.git` (a submodule, another worktree or a repo of its own)."""
    wanted = pattern_regex(pattern)
    found = []
    for directory, names, files in os.walk(root):
        names[:] = [
            n for n in names if n.lower() != ".git" and not os.path.lexists(os.path.join(directory, n, ".git"))
        ]
        for name in files:
            path = Path(directory) / name
            if name.lower() != ".git" and wanted.fullmatch(path.relative_to(root).as_posix()):
                found.append(path)
    return sorted(found)


def is_tracked(git: Git) -> Callable[[str], bool]:
    """Whether git tracks a path (relative to the root), here or in a submodule."""
    names = set(git.run("ls-files", "-z", "--recurse-submodules").split("\0"))
    entries = (e.split("\t", 1) for e in git.run("ls-files", "-z", "--stage").split("\0") if e)
    # whatever lies under a gitlink belongs to that submodule, checked out as one or not
    links = tuple(name + "/" for meta, name in entries if meta.startswith("160000 "))
    return lambda rel: rel in names or rel.startswith(links)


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


Stamp = Dict[Path, Tuple[int, int, int]]


def _stamps(root: Path, pattern: str) -> Stamp:
    """What tells a file apart from what it was before: inode, size, time of change."""
    found = {}
    for path in _matching(root, pattern):
        try:
            info = path.lstat()
        except OSError:
            continue
        found[path] = (info.st_ino, info.st_size, info.st_mtime_ns)
    return found


def _stderr_cause(stderr: bytes) -> str:
    """One line of cause from a failed command's stderr (DEC-1): the last non-empty line, shown whole
    or cut at 200 characters with an ending `…`; a line shaped like a secret becomes a digest of that
    line, never the value (INV-015). Empty when stderr holds no line to show."""
    if not stderr:
        return ""
    text = stderr.decode("utf-8", "replace")
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if not lines:
        return ""
    last = lines[-1]
    hits = scan_secrets(last)
    if hits:
        return "dòng stderr giống %s; dòng đó: sha256:%s" % (
            hits[0].kind,
            hashlib.sha256(last.encode("utf-8")).hexdigest(),
        )
    if len(last) > 200:
        return last[:199] + "…"
    return last


def _try(git: Git, command: Command, timeout: float) -> Optional[str]:
    """Run one command; what went wrong, or None. Its report must be a file the command wrote."""
    argv = split_command(command.argv_text)
    program = find_program(git.root, argv[0])
    if program is None:
        return "không tìm thấy chương trình của lệnh"
    before = _stamps(git.root, command.report) if command.report is not None else {}
    try:
        proc = subprocess.run(
            [program, *argv[1:]],
            cwd=str(git.root),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,  # the output of a command may hold secrets
            stderr=subprocess.PIPE,  # held in memory only (DEC-1); shown scanned, one line
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return "chạy quá %d giây" % timeout
    except OSError as e:
        return "không chạy được: %s" % e.strerror
    if proc.returncode != 0:
        cause = _stderr_cause(proc.stderr or b"")
        if cause:
            return "mã thoát %d; %s" % (proc.returncode, cause)
        return "mã thoát %d; chạy lệnh đó bằng tay để xem lỗi" % proc.returncode
    if command.report is None:
        return None
    reports = [p for p, stamp in _stamps(git.root, command.report).items() if before.get(p) != stamp]
    if not reports:
        return "lệnh chạy xong mà không ghi báo cáo nào ở `Report`"
    for report in reports:
        try:
            tag = ElementTree.parse(str(report)).getroot().tag
        except (OSError, ElementTree.ParseError):
            return "báo cáo không đọc được dạng XML"
        if tag not in ("testsuite", "testsuites"):
            return "báo cáo không phải JUnit XML"
    return None


def _name(path: str) -> str:
    """A file name as it may be printed: escaped if a terminal would not show it as it is."""
    return ascii(path) if any(_hidden(c) or c == "\t" for c in path) else path


def trial(console: Console, git: Git, declaration: Declaration, timeout: float = TIMEOUT) -> bool:
    """`declaration check --run`: run the `test` and `e2e` commands once the person says so.

    They come from a file nobody may have approved yet, hence the person, who is shown the commands and
    every file that will be deleted first: the old reports, none of them tracked by git.
    """
    require_human(console)
    chosen = [c for stage in ("implement", "verify") for c in declaration.commands(stage) if c.kind in ("test", "e2e")]
    tracked = is_tracked(git)
    stale: Set[Path] = set()
    blocked: Set[Command] = set()
    console.write("Sẽ chạy ở %s:" % git.root)
    for command in chosen:
        console.write("  [%s] %s    (Report: %s)" % (command.kind, command.argv_text, command.report or "none"))
        if command.report is None:
            continue
        old = _matching(git.root, command.report)
        if any(tracked(p.relative_to(git.root).as_posix()) for p in old):
            blocked.add(command)
            console.write("  (không chạy lệnh này: `Report` khớp một file git đang theo dõi)")
        else:
            stale.update(old)
    console.write("Sẽ xoá trước khi chạy (báo cáo cũ):" if stale else "Không xoá file nào.")
    for path in sorted(stale):
        console.write("  xoá: %s" % _name(path.relative_to(git.root).as_posix()))
    if console.ask(RUN_PROMPT) != "yes":
        raise Refused("không chạy lệnh nào: câu trả lời không phải `yes`")
    for path in sorted(stale):  # exactly those listed
        try:
            path.unlink()
        except FileNotFoundError:
            pass
        except OSError as e:
            raise Refused("không xoá được báo cáo cũ %s: %s" % (_name(str(path)), e.strerror)) from e
    passed = True
    for command in chosen:
        if command in blocked:
            wrong: Optional[str] = "`Report` khớp một file git đang theo dõi; máy không xoá nó"
        else:
            wrong = _try(git, command, timeout)
        passed = passed and wrong is None
        console.write("  [%s] %s: %s" % (command.kind, command.argv_text, wrong or "đạt"))
    return passed
