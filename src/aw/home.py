"""What the person of an agent session does in the checkout the works start from (D-225).

No work is there, so the one thing to approve is the declaration of the repo; for the rest `/aw` says where each
work waits. The agent of that checkout has no guard, so an approval always takes the code of what was shown.
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Optional

from aw import closing, commands, declaration, init, loop, rules, scan, work
from aw.console import Refused
from aw.git import Git, GitError
from aw.pending import place
from aw.person import VIA, Answer, Reply
from aw.secrets import scan_secrets
from aw.state import StateError
from aw.store import WorkDir
from aw.text import digest

_SETUP = "/aw-setup"
_START = "/aw-start <YYYY-MM-DD-tên-ngắn> --target <nhánh đích>"
_PROBLEMS = 6
_WORKS = 12  # each costs about a second to look at


def code_of(waiting: declaration.Waiting) -> str:
    """Four characters that change with the text of any part shown."""
    return digest("\n".join("%s %s" % (p, waiting.digests[p]) for p in waiting.parts)).split(":", 1)[1][:4].upper()


def _not_ready(git: Git) -> Optional[str]:
    """Why there is no declaration to look at yet; None when it can be read."""
    if not (git.root / declaration.PATH).is_file():
        return "aw · repo này chưa có lời khai. Gõ %s: agent điền, bạn duyệt." % _SETUP
    problems = declaration.parse_declaration(declaration.read_worktree(git))[1]
    if not problems:
        return None
    more = ["  … và %d chỗ nữa" % (len(problems) - _PROBLEMS)] if len(problems) > _PROBLEMS else []
    return "\n".join(
        ["aw · lời khai còn %d chỗ phải điền hay sửa, chưa duyệt được:" % len(problems)]
        + ["  " + str(p) for p in problems[:_PROBLEMS]]
        + more
        + ["Gõ %s: agent điền tiếp." % _SETUP]
    )


def _package(git: Git, waiting: declaration.Waiting) -> str:
    code = code_of(waiting)
    here = git.run("branch", "--show-current").strip() or "HEAD"
    out = ["aw · cài đặt   lời khai của repo (`%s`, nhánh `%s`)" % (declaration.PATH, here), "", "CHỜ BẠN DUYỆT · một mã duyệt cả lời khai"]
    quiet: Dict[str, List[str]] = {"none": [], "default": []}  # the parts that say nothing take one line
    for part in waiting.parts:
        body = waiting.declaration.job.text(part).strip().split("\n")
        body = body[1:] if body and body[0].startswith("#") else body
        said = "\n".join(line for line in body if line.strip()).strip()
        if said.strip("`") in quiet:
            quiet[said.strip("`")].append(part)
            continue
        out += ["", "  " + part + ("" if part in waiting.missing else " (đổi so với bản đã commit)")]
        out += ["    " + line for line in said.split("\n")]
    out.append("")
    if quiet["none"]:
        out.append("  Không khai (`none`): %s" % ", ".join(quiet["none"]))
    if quiet["default"]:
        out.append("  Mặc định của engine: %s" % ", ".join(quiet["default"]))
    notes = scan.undeclared(git, waiting.declaration)
    if notes:
        out += ["", "CHÚ Ý"] + ["  " + line for line in notes]
    out += [
        "",
        "GÕ TIẾP",
        "  /aw-approve %s   duyệt; engine ghi dấu và commit lời khai" % code,
        "  /aw <điều muốn đổi>   bảo agent sửa",
        "",
        "Mã %s là dấu vân của đúng nội dung trên. Nội dung đổi thì mã đổi." % code,
    ]
    return "\n".join(out)


_TURNS = {"human": "chờ bạn", "stuck": "chờ bạn", "session": "cần một phiên mới để chấm", "done": "đã xong", "directive": "tới lượt agent: đọc lời bạn vừa nói", "paused": "đang tạm dừng", "cancelled": "đã huỷ"}


def _works(git: Git) -> List[str]:
    """Each work with a worktree on this machine: where it is, whose turn it is."""
    found = [(path, name) for path, name in ((p, work._work_of(b or "")) for p, b in git.worktrees()) if name is not None]
    out: List[str] = []
    done: List[Path] = []
    for path, name in sorted(found, key=lambda f: f[1], reverse=True)[:_WORKS]:
        try:
            step = loop.peek(commands.factory(WorkDir(Git(path), name)))
            stage, turn = place(step.stage), _TURNS.get(step.kind, "tới lượt agent")
        except (Refused, GitError, StateError, OSError, ValueError, NotImplementedError) as e:
            stage, turn = "?", "không đọc được (%s)" % type(e).__name__
        if turn in (_TURNS["done"], _TURNS["cancelled"]):
            done.append(path)
            continue
        out += ["  %s · %s: %s" % (name, stage, turn), "      mở phiên ở %s rồi gõ /aw" % path]
    if len(found) > _WORKS:
        out.append("  … và %d việc cũ hơn: xem `aw status`" % (len(found) - _WORKS))
    if done:
        out.append("  %d việc đã xong hay đã huỷ, worktree còn trên máy; không cần nữa thì gõ ở terminal:" % len(done))
        out += ["      " + closing.removal(path) for path in done]
    return out


def screen(git: Git) -> str:
    """`/aw` alone: the declaration while it waits, else the works."""
    early = _not_ready(git)
    if early is not None:
        return early
    waiting = declaration.waiting(git)
    if waiting.parts:
        return _package(git, waiting)
    if git.run("branch", "--show-current").strip() == init.BRANCH:
        return (
            "aw · lời khai đã duyệt, còn nằm ở nhánh `%s`: phải merge vào nhánh đích thì việc mới dùng được.\n"
            "Gõ %s: agent đẩy nhánh, mở PR và nói bạn làm gì tiếp." % (init.BRANCH, _SETUP)
        )
    works = _works(git)
    lines = ["aw · các việc của repo này:"] + works if works else ["aw · repo đã cài xong, chưa có việc nào."]
    return "\n".join(lines + ["Việc mới: gõ " + _START])


def _approve(git: Git, words: str, typed: str) -> Answer:
    early = _not_ready(git)
    if early is not None:
        return Answer(False, early)
    waiting = declaration.waiting(git)
    if not waiting.parts:
        return Answer(False, "aw · không có gì chờ bạn duyệt ở đây; gõ /aw để xem các việc")
    code = code_of(waiting)
    if words.upper() != code:
        why = "mã %s không phải của lời khai đang chờ" % words if words else "duyệt lời khai luôn cần gõ mã"
        return Answer(False, "aw · CHƯA duyệt: %s\n\n%s" % (why, _package(git, waiting)))
    done = declaration.approve(Reply(mark={"via": VIA, "code": code, "words": commands._typed(typed, "lệnh")}), git)
    return Answer(True, "aw · đã duyệt lời khai: %s" % " ".join(done.split("\n")))


def command(git: Git, name: str, words: str, typed: str) -> Answer:
    """`/aw`, `/aw-approve` or `/aw-reject` typed in a checkout that is not the worktree of a work."""
    words = words.strip()
    if scan_secrets(typed) or scan_secrets(words):
        return Answer(False, "aw · CHƯA ghi: lệnh giống một secret nên không ghi (không in lại)")
    try:
        if name == "aw-approve":
            return _approve(git, words, typed)
        if name == "aw-reject":
            return Answer(False, "aw · ở đây không có gì để từ chối. Muốn đổi lời khai thì gõ: /aw <điều muốn đổi>")
        if name == "aw-rule":
            if words:
                raise Refused("luật đặt ở phiên của một việc, hay ở terminal: `aw rule add \"<dòng>\"`, `aw rule drop <số>`")
            return Answer(False, rules.listing(git))
        if words:
            return Answer(True, "aw · chưa ghi: ngoài một việc, lời này chỉ gửi cho agent. Giao việc thì gõ /aw-start rồi gõ lời ở phiên của việc.")
        return Answer(False, screen(git))
    except Refused as e:
        return Answer(False, "aw · CHƯA ghi: %s" % e)
