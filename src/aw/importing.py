"""`aw import`: a document written elsewhere is given to the agent as material (spec SP4c2 §5.6).

The person gives the file; the engine checks it and keeps it as `imports/<artifact>.md`. It is never the
artifact itself: the agent moves what is in it into the format and saves it the usual way, so every check
still runs on what is saved.
"""

from __future__ import annotations

from pathlib import Path

from aw import comments
from aw.console import Console, Refused, require_human
from aw.secrets import scan_secrets
from aw.store import WorkDir, save_import
from aw.text import normalise_str

IMPORTABLE = ("requirements", "design", "task-plan")
IMPORT_LIMIT = comments.IMPORT_LIMIT
_FILES = {"requirements": "requirements.md", "design": "design.md", "task-plan": "task-plan.md"}
_ELSEWHERE = {
    "work-item": "nguồn của việc đi bằng `aw source add`, không nhập cả work item",
    "change": "`change.md` do agent viết khi làm; để mang việc đã làm dở sang, dùng `aw start <tên> --target <nhánh> --from <nhánh>`",
    "review-report": "báo cáo rà do máy dựng từ đúng bản thay đổi; không nhập",
    "delivery": "`delivery.md` do agent soạn, người đặt `Release`; không nhập",
    "evidence": "bằng chứng do máy ghi; không nhập",
    "approvals": "dấu duyệt chỉ ghi bằng lệnh của người; không nhập",
    "state": "`state.json` do máy giữ; không nhập",
}


def add(console: Console, work: WorkDir, artifact: str, path: Path) -> str:
    require_human(console)
    from aw import commands, loop

    if artifact in _ELSEWHERE:
        raise Refused("không nhập `%s`: %s" % (artifact, _ELSEWHERE[artifact]))
    if artifact not in IMPORTABLE:
        raise Refused("không nhập được `%s`; nhập được: %s" % (artifact, ", ".join(IMPORTABLE)))
    ctx = commands.build(work)
    if "approvals" in ctx.problems:
        raise Refused(ctx.problems["approvals"])
    if work.read(_FILES[artifact]) is not None:
        raise Refused("`%s` đã có bản lưu; agent sửa bản đó, không nhập đè" % artifact)
    order = ctx.contract.stage_ids()
    stage = loop.stage_of(ctx, artifact)
    now = loop.current_stage(commands.factory(work))
    if stage is None or (now in order and order.index(stage) < order.index(now)):
        raise Refused("stage `%s` của `%s` đã xong; mở lại bằng `aw reopen` rồi nhập" % (stage, artifact))
    try:
        if not path.is_file():
            raise Refused("%s không phải file thường; chưa ghi gì" % path)
        with open(path, "rb") as f:
            data = f.read(IMPORT_LIMIT + 1)  # never more than the limit, whatever stat said
        if len(data) > IMPORT_LIMIT:
            raise Refused("file quá %d byte; chưa ghi gì" % IMPORT_LIMIT)
    except OSError as e:
        raise Refused("không đọc được %s: %s" % (path, e)) from None
    try:
        text = comments.clean(data.decode("utf-8"))
    except UnicodeError:
        raise Refused("file không phải UTF-8; chưa ghi gì") from None
    hits = scan_secrets(text)
    if hits:  # never quoted back
        where = ", ".join("%s (dòng %d)" % (h.kind, h.line) for h in hits[:5])
        raise Refused("file giống chứa secret nên không ghi: %s; bỏ đoạn đó rồi chạy lại" % where)
    saved = save_import(work, artifact, normalise_str(text + "\n"), "aw: nhập tài liệu cho %s" % artifact)
    if not saved.ok:
        raise Refused("không ghi được: %s" % "; ".join(saved.messages()))
    return "đã giữ ở `imports/%s.md`; agent chuyển nó vào khuôn rồi `aw save`" % artifact
