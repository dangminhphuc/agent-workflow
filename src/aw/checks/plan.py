"""The checks of `plan` (spec SP4a §5.3; capabilities in `interface/stages/00-plan.md`)."""

from __future__ import annotations

import re
from typing import Dict, List, Optional, Tuple

from aw.checks import Context, Finding, base_of, approval_problem, need
from aw.formats import source_path
from aw.formats.read import Doc
from aw.git import GitError
from aw.pointers import SOURCE, resolve, shown
from aw.secrets import mask_pii
from aw.store import REDACTED_SECRET, WORK_ITEM_FILE, sources_in
from aw.text import digest, normalise
from aw.work import target_refs

TRUST = ("trusted", "untrusted")
NO_BASE = "none"
REDACTED_PII = "[redacted: pii]"
SECRET_BODY = "> " + REDACTED_SECRET
_MARK = re.compile(r"\[[ \t]*redacted\b[^\]\n]*\]?", re.IGNORECASE)
_PII_MARK = re.compile(r"\{\{[ \t]*pii[ \t]*:", re.IGNORECASE)
_QUOTE = re.compile(r"^> ?", re.MULTILINE)
_NUMBER = re.compile(r"[1-9][0-9]{0,5}")
_ENGINE_DIRS = ("aw/", "docs/aw/")


def _rows(doc: Doc) -> List[Dict[str, str]]:
    return doc.tables.get("Sources", [])


def _sources(ctx: Context, code: str) -> Tuple[Dict[int, Doc], List[Finding]]:
    """Every saved source file, read; one that cannot be read is a finding."""
    docs: Dict[int, Doc] = {}
    findings: List[Finding] = []
    for n in ctx.source_numbers():
        doc, found = need(ctx, source_path(n), code)
        findings += found
        if doc is not None:
            docs[n] = doc
    return docs, findings


def _paragraphs(docs: Dict[int, Doc]) -> List[Tuple[str, str]]:
    """(pointer `src:n.m`, body as saved) of every paragraph."""
    return [("src:%d.%s" % (n, item.id[1:]), item.body) for n, doc in sorted(docs.items()) for item in doc.items]


def target_head(ctx: Context, target: str) -> Optional[str]:
    """The head of the branch `target` as `aw start` takes it: the local branch, else `origin/<name>`."""
    refs = target_refs(ctx.git, target)
    return ctx.git.head(refs[0]) if refs else None


def plan_01(ctx: Context) -> List[Finding]:
    """Job type in the contract; at least one source; `Base` a real commit, or `none` while the target
    has no code; `Target` a real branch."""
    code = "CAP-plan-01"
    doc, findings = need(ctx, WORK_ITEM_FILE, code)
    if doc is None:
        return findings
    job = doc.head.get("Job type", "")
    if job not in ctx.contract.job_types():
        known = ", ".join("`%s`" % t for t in ctx.contract.job_types())
        findings.append(Finding(code, "loại việc `%s` không có trong hợp đồng; chọn một trong %s" % (shown(job), known), WORK_ITEM_FILE))
    if not _rows(doc):
        findings.append(Finding(code, "work item chưa có nguồn nào ở `## Sources`", WORK_ITEM_FILE))
    target = doc.head.get("Target", "")
    try:
        head = target_head(ctx, target)
    except GitError as e:
        return findings + [Finding(code, "không đọc được nhánh đích: %s" % e, WORK_ITEM_FILE)]
    if head is None:
        findings.append(
            Finding(code, "nhánh đích `%s` không có (nhánh cục bộ hay `origin/<tên>`, không phải `aw/*`)" % shown(target), WORK_ITEM_FILE)
        )
    base = doc.head.get("Base", "")
    if base == NO_BASE:
        if head is not None and any(not p.startswith(_ENGINE_DIRS) for p in ctx.git.ls(head, "")):
            findings.append(
                Finding(code, "`Base: none` chỉ dùng khi nhánh đích chưa có mã (không file nào ngoài `aw/`, `docs/aw/`)", WORK_ITEM_FILE)
            )
    else:
        _, problem = base_of(ctx.git, base)
        if problem is not None:
            findings.append(Finding(code, "`Base` không dùng được: %s" % problem, WORK_ITEM_FILE))
    synced = ctx.state.other.get("sync")
    if isinstance(synced, dict) and isinstance(synced.get("target_head"), str) and base != synced["target_head"]:
        findings.append(
            Finding(code, "sau `aw sync`, `Base` phải là đầu nhánh đích vừa kéo về: %s" % synced["target_head"], WORK_ITEM_FILE)
        )
    return findings


def plan_03(ctx: Context) -> List[Finding]:
    """The person confirmed the work item as it is now (its approval is in force)."""
    problem = approval_problem(ctx, "work-item")
    return [] if problem is None else [Finding("CAP-plan-03", problem + ": người chạy `aw approve work-item`", WORK_ITEM_FILE)]


def plan_04(ctx: Context) -> List[Finding]:
    """Each source of the table has its file, with at least one paragraph, and a trust label; no source
    file is outside the table."""
    code = "CAP-plan-04"
    doc, findings = need(ctx, WORK_ITEM_FILE, code)
    if doc is None:
        return findings
    listed = set()
    for row in _rows(doc):
        number = row.get("Source", "")
        if not _NUMBER.fullmatch(number):
            findings.append(Finding(code, "cột `Source` phải là số nguồn viết trơn", WORK_ITEM_FILE))
            continue
        if int(number) in listed:
            findings.append(Finding(code, "nguồn %s có hai dòng ở `## Sources`; mỗi nguồn một dòng" % number, WORK_ITEM_FILE))
            continue
        listed.add(int(number))
        rel = source_path(int(number))
        source, found = need(ctx, rel, code)
        findings += found
        if source is not None:
            if source.title != "Source %s" % number:
                findings.append(Finding(code, "tiêu đề phải là `# Source %s`" % number, rel))
            if not source.items:
                findings.append(Finding(code, "nguồn %s không có đoạn nào" % number, rel))
        if row.get("Trust") not in TRUST:
            findings.append(Finding(code, "nguồn %s cần nhãn tin cậy `trusted` hoặc `untrusted`" % number, WORK_ITEM_FILE))
    for n in ctx.source_numbers():
        if n not in listed:
            findings.append(Finding(code, "nguồn %d có file mà không có dòng ở `## Sources`" % n, source_path(n)))
    return findings


def plan_05(ctx: Context) -> List[Finding]:
    """A source in any approval of the work item keeps its digest and is not deleted; a changed source
    is a new one with `Replaces` naming another source of the table."""
    code = "CAP-plan-05"
    findings: List[Finding] = []
    if "approvals" in ctx.problems:
        findings.append(Finding(code, ctx.problems["approvals"]))
    for rel, digests in sorted(sources_in(ctx.records).items()):
        try:
            now: Optional[str] = digest(normalise(ctx.work.path.joinpath(*rel.split("/")).read_bytes()))
        except FileNotFoundError:
            findings.append(Finding(code, "nguồn đã được xác nhận bị xoá; khôi phục nó", rel))
            continue
        except (OSError, UnicodeDecodeError):
            now = None
        if digests != {now}:
            findings.append(
                Finding(code, "nguồn đã được xác nhận bị sửa; khôi phục bản đã xác nhận, nguồn đổi thì thêm nguồn mới có `Replaces`", rel)
            )
    doc, found = need(ctx, WORK_ITEM_FILE, code)
    if doc is None:
        return findings + found
    numbers = {row.get("Source", "") for row in _rows(doc)}
    for row in _rows(doc):
        replaces = row.get("Replaces", "")
        if replaces == "none":
            continue
        if replaces not in numbers or replaces == row.get("Source"):
            findings.append(
                Finding(code, "`Replaces` của nguồn %s phải là `none` hay số một nguồn khác trong bảng" % shown(row.get("Source", "")), WORK_ITEM_FILE)
            )
    return findings


def plan_06(ctx: Context) -> List[Finding]:
    """Paragraph ids run on (a dropped paragraph keeps its id); every mark is `[redacted: secret]` as a
    whole paragraph or `[redacted: pii]`; every `NOTICE` points at a paragraph that is there."""
    code = "CAP-plan-06"
    docs, findings = _sources(ctx, code)
    for pointer, body in _paragraphs(docs):
        rel = source_path(int(pointer[4:].split(".")[0]))
        if body == SECRET_BODY:
            continue
        for mark in _MARK.findall(body):
            if mark != REDACTED_PII:
                findings.append(
                    Finding(
                        code,
                        "đoạn %s có dấu che sai dạng: chỉ `[redacted: pii]` tại chỗ, hay cả đoạn `> [redacted: secret]`" % pointer,
                        rel,
                    )
                )
                break
    item, found = need(ctx, WORK_ITEM_FILE, code)
    if item is None:
        return findings + found
    for notice in item.items:
        if not notice.id.startswith("NOTICE-"):
            continue
        pointer = notice.fields.get("Paragraph", "")
        error = resolve(pointer, ctx) if SOURCE.fullmatch(pointer) else "phải là con trỏ đoạn `src:<nguồn>.<đoạn>`"
        if error is not None:
            findings.append(Finding(code, "`%s` trỏ tới đoạn không có: %s" % (notice.id, error), WORK_ITEM_FILE, notice.line))
    return findings


def plan_07(ctx: Context) -> List[Finding]:
    """No saved source still holds what the declaration's masking patterns match, nor a `{{pii:` mark."""
    code = "CAP-plan-07"
    docs, findings = _sources(ctx, code)
    if ctx.declaration is None:
        why = ctx.problems.get("declaration") or ctx.problems.get("base") or "chưa đọc được lời khai"
        return findings + [Finding(code, "không biết mẫu che dữ liệu cá nhân: %s" % why)]
    enabled, patterns = ctx.declaration.declaration.masking()
    for pointer, body in _paragraphs(docs):
        rel = source_path(int(pointer[4:].split(".")[0]))
        text = _QUOTE.sub("", body)
        if _PII_MARK.search(text):
            findings.append(Finding(code, "đoạn %s còn dấu `{{pii:` chưa được che" % pointer, rel))
            continue
        try:
            masked = mask_pii(text, patterns, enabled)
        except ValueError as e:
            return findings + [Finding(code, "mẫu che của lời khai không dùng được: %s" % e)]
        if masked != text:
            findings.append(Finding(code, "đoạn %s còn chỗ khớp mẫu che dữ liệu cá nhân; lưu lại nguồn để máy che" % pointer, rel))
    return findings


def plan_08(ctx: Context) -> List[Finding]:
    """Each paragraph dropped for a secret has a `NOTICE`."""
    code = "CAP-plan-08"
    docs, findings = _sources(ctx, code)
    item, found = need(ctx, WORK_ITEM_FILE, code)
    if item is None:
        return findings + found
    dropped = {pointer for pointer, body in _paragraphs(docs) if body == SECRET_BODY}
    # one way only: a source recorded again moves its paragraphs, and a `NOTICE` (machine-written,
    # never removed) may then name a paragraph that holds no secret any more
    noticed = {n.fields.get("Paragraph", "") for n in item.items if n.id.startswith("NOTICE-")}
    for pointer in sorted(dropped - noticed):
        findings.append(Finding(code, "đoạn %s bị bỏ vì secret mà không có `NOTICE` nào báo người duyệt" % pointer, WORK_ITEM_FILE))
    return findings
