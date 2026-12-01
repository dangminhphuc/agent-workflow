"""The checks of `design` (spec SP4b1 §5.7; capabilities in `interface/stages/02-design.md`)."""

from __future__ import annotations

import re
from typing import List, Optional, Set

from aw import decisions
from aw.checks import Context, Finding, approval_problem, need
from aw.checks.require import REQUIREMENTS_FILE, effective_risk, human_fields
from aw.formats.read import Doc, Item
from aw.formats.requirements import NONE
from aw.markdown import ListItem, lex_blocks
from aw.pointers import resolve, shown, split_list

DESIGN_FILE = "design.md"
BOUNDARIES = "Trust boundaries"
BOUNDARY_PARTS = ("Entry points", "Authorization", "Sensitive data", "Crossings")
_REQ = re.compile(r"REQ-[1-9][0-9]{0,8}")
_PATTERN_LINE = re.compile(r"`([^`\s][^`]*)`(?:\s.*)?", re.DOTALL)
_OPTION = "Option "
_SUBHEADING = re.compile(r"###[ \t]+(.*?)[ \t]*")


def _items(doc: Doc, prefix: str) -> List[Item]:
    return [i for i in doc.items if i.id.startswith(prefix + "-")]


def is_high(ctx: Context) -> bool:
    """A work whose risk cannot be read counts as `high`: nothing is skipped by breaking a file."""
    parsed = ctx.parsed(REQUIREMENTS_FILE)
    if parsed.doc is None or parsed.error is not None:
        return True
    return effective_risk(parsed.doc) != "normal"


def options(item: Item) -> List[str]:
    """The letters of the options of a decision."""
    return [name[len(_OPTION) :] for name in item.subsections if name.startswith(_OPTION)]


def code_patterns(doc: Doc) -> Optional[List[str]]:
    """The path patterns of `## Existing code`: `[]` for `none`, None when a line is of another shape."""
    section = doc.sections.get("Existing code")
    if section is None:
        return None
    if section.body.strip() == NONE:
        return []
    found: List[str] = []
    for block in lex_blocks(section.body)[0]:
        m = _PATTERN_LINE.fullmatch(block.text) if isinstance(block, ListItem) and not block.ordered else None
        if m is None:
            return None
        found.append(m.group(1))
    return found or None


def _served(ctx: Context, item: Item, findings: List[Finding], code: str) -> Set[str]:
    """The requirements `item` says it serves, each checked."""
    where = (DESIGN_FILE, item.field_lines.get("Serves", item.line))
    served: Set[str] = set()
    entries = split_list(item.fields.get("Serves", ""))
    if all(e in ("", NONE) for e in entries):
        findings.append(Finding(code, "`%s` không phục vụ yêu cầu nào (`Serves`)" % item.id, *where))
        return served
    for entry in entries:
        if not _REQ.fullmatch(entry):
            findings.append(Finding(code, "`%s` chỉ được phục vụ yêu cầu `REQ-n`, không phải `%s`" % (item.id, shown(entry)), *where))
            continue
        error = resolve(entry, ctx)
        if error is not None:
            findings.append(Finding(code, "con trỏ `%s` của `%s` không giải được: %s" % (entry, item.id, error), *where))
        else:
            served.add(entry)
    return served


def decision_problems(ctx: Context, item: Item) -> List[Finding]:
    """What keeps a decision from being put before the person: what it serves, and its options."""
    code = "CAP-design-01"
    findings: List[Finding] = []
    _served(ctx, item, findings, code)
    if len(options(item)) < 2:
        said = "`%s` phải có ít nhất hai phương án (`### Option A`, `### Option B`)" % item.id
        findings.append(Finding(code, said, DESIGN_FILE, item.line))
    return findings


def design_01(ctx: Context) -> List[Finding]:
    """Existing code listed; each decision whole; every requirement served by a description part."""
    code = "CAP-design-01"
    doc, findings = need(ctx, DESIGN_FILE, code)
    requirements, found = need(ctx, REQUIREMENTS_FILE, code)
    findings += found
    if doc is None or requirements is None:
        return findings
    if code_patterns(doc) is None:
        findings.append(
            Finding(code, "`## Existing code` phải là `none`, hoặc gạch đầu dòng mà mỗi dòng mở bằng mẫu đường dẫn trong backtick", DESIGN_FILE)
        )
    high = is_high(ctx)
    for item in _items(doc, "DEC"):
        findings += decision_problems(ctx, item)
        letters = options(item)
        chosen = item.fields.get("Chosen", "")
        if not high and chosen not in letters:
            findings.append(
                Finding(code, "`Chosen` của `%s` phải là chữ của một phương án của nó" % item.id, DESIGN_FILE, item.field_lines.get("Chosen", item.line))
            )
    described: Set[str] = set()
    for item in _items(doc, "DES"):
        described |= _served(ctx, item, findings, code)
    for requirement in _items(requirements, "REQ"):
        if requirement.id not in described:
            findings.append(Finding(code, "`%s` chưa được phần mô tả (`DES-n`) nào ghi là phục vụ" % requirement.id, DESIGN_FILE))
    return findings


def design_08(ctx: Context) -> List[Finding]:
    """`high`: every decision holds the person's reason and the agent's critique."""
    code = "CAP-design-08"
    if not is_high(ctx):
        return []
    doc, findings = need(ctx, DESIGN_FILE, code)
    if doc is None:
        return findings
    for item in _items(doc, "DEC"):
        for name, whose in (("Reason", "lý do chọn của người duyệt"), ("Critique", "lời phản biện của agent")):
            if name not in item.subsections:
                findings.append(Finding(code, "`%s` thiếu `### %s` (%s)" % (item.id, name, whose), DESIGN_FILE, item.line))
    return findings


def _subsections(body: str) -> List[List[str]]:
    """[name, text] of each `###` part of a section body."""
    found: List[List[str]] = []
    for line in body.split("\n"):
        m = _SUBHEADING.fullmatch(line)
        if m:
            found.append([m.group(1), ""])
        elif found:
            found[-1][1] += line + "\n"
    return found


def design_09(ctx: Context) -> List[Finding]:
    """`high`: the trust boundaries, each of the four parts filled, each crossing with its handling."""
    code = "CAP-design-09"
    if not is_high(ctx):
        return []
    doc, findings = need(ctx, DESIGN_FILE, code)
    if doc is None:
        return findings
    section = doc.sections.get(BOUNDARIES)
    if section is None:
        return [Finding(code, "việc `high` phải có phần `## %s`" % BOUNDARIES, DESIGN_FILE)]
    parts = {name: text.strip() for name, text in _subsections(section.body)}
    for name in BOUNDARY_PARTS:
        if not parts.get(name):
            findings.append(Finding(code, "`## %s` thiếu hay để trống `### %s` (không có thì ghi `none`)" % (BOUNDARIES, name), DESIGN_FILE, section.line))
    crossings = parts.get("Crossings", "")
    if crossings and crossings != NONE:
        for block in lex_blocks(crossings)[0]:
            place, dash, handling = block.text.partition(" — ") if isinstance(block, ListItem) else ("", "", "")
            if not (place.strip() and dash and handling.strip()):
                findings.append(
                    Finding(code, "mỗi chỗ vượt ranh giới phải là một gạch đầu dòng `<chỗ> — <cách xử lý>`", DESIGN_FILE, section.line)
                )
                break
    return findings


def design_04(ctx: Context) -> List[Finding]:
    """The person agreed to each decision as it is now, then approved `design` as it is now."""
    code = "CAP-design-04"
    doc, findings = need(ctx, DESIGN_FILE, code)
    if doc is None:
        return findings
    high = is_high(ctx)
    for item in _items(doc, "DEC"):
        if not decisions.kept(ctx, doc, item.id, high):
            findings.append(
                Finding(code, "người chưa duyệt quyết định `%s` như nó đang là" % item.id, DESIGN_FILE, item.line)
            )
    problem = approval_problem(ctx, "design")
    if problem is not None:
        findings.append(Finding(code, problem + ": người chạy `aw approve design`", DESIGN_FILE))
    return findings


def design_06(ctx: Context) -> List[Finding]:
    """`Durable` holds what the person set (`no` without a record)."""
    code = "CAP-design-06"
    doc, findings = need(ctx, DESIGN_FILE, code)
    if doc is None:
        return findings
    return findings + human_fields(ctx, doc, DESIGN_FILE, code, ("Durable",))


def design_07(ctx: Context) -> List[Finding]:
    """`high`: the person chose in each decision and kept the choice after the critique."""
    code = "CAP-design-07"
    if not is_high(ctx):
        return []
    doc, findings = need(ctx, DESIGN_FILE, code)
    if doc is None:
        return findings
    for item in _items(doc, "DEC"):
        if not decisions.chosen(ctx, doc, item.id):
            findings.append(
                Finding(code, "việc `high`: người chưa chọn ở `%s`; người chạy `aw choose %s`" % (item.id, item.id), DESIGN_FILE, item.line)
            )
        elif not decisions.kept(ctx, doc, item.id, True):
            findings.append(
                Finding(code, "việc `high`: người chưa giữ lựa chọn ở `%s` sau phản biện" % item.id, DESIGN_FILE, item.line)
            )
    return findings
