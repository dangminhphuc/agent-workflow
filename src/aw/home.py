"""What the person of an agent session does in the checkout the works start from (D-225).

No work is there, so the one thing to approve is the declaration of the repo; for the rest `/aw` says where each
work waits. The agent of that checkout has no guard, so an approval always takes the code of what was shown.
"""

from __future__ import annotations

import unicodedata
from pathlib import Path
from typing import Dict, List, Optional

from aw import closing, commands, declaration, init, loop, rules, scan, session, work
from aw.console import Console, Refused
from aw.git import Git, GitError
from aw.pending import place
from aw.person import VIA, Answer, Reply
from aw.secrets import scan_secrets
from aw.state import StateError
from aw.store import WorkDir
from aw.text import digest

_SETUP = "/aw-setup"
_START = "/aw <việc bạn muốn>"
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
        out += ["  %s · %s: %s" % (name, stage, turn), "      gõ /aw %s để làm nó ở phiên này, hay mở phiên ở %s" % (name, path)]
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


_SETTING_UP = "aw · chưa ghi: lời khai của repo chưa duyệt xong nên chưa giao việc được; lời này chỉ gửi cho agent."
_NOT_ASKED = "aw · chưa ghi gì: đọc như câu hỏi, agent trả lời. Là việc muốn giao thì gõ lại, thêm dấu chấm ở cuối."
_KEPT = "aw · đã giữ lời bạn. Agent tạo việc từ lời đó rồi làm tiếp ở phiên này; Claude Code hỏi cho vào worktree thì bấm đồng ý."


def _words(git: Git, words: str, said_by: str) -> Answer:
    """`/aw <words>` where no work is: the name of a work to go on with, or what the person wants done. They are kept until
    the agent's `aw start --asked` makes a work of them, with the words as its first source (spec SP10 §7 q. 5)."""
    from aw import person as speaking  # the rules of words are the same in a work; not loaded for the other commands

    words = unicodedata.normalize("NFC", words).strip()
    if speaking._question(words):
        return Answer(True, _NOT_ASKED)
    if _not_ready(git) is not None or declaration.waiting(git).parts or git.run("branch", "--show-current").strip() == init.BRANCH:
        return Answer(True, _SETTING_UP)
    main = work._main_worktree(git)
    if main != git.root:
        raise Refused("một phiên chỉ gắn với việc khi mở ở checkout chính: %s" % main)
    works = work.worktree_of(git)
    if words in works:
        session.keep(git.root, said_by, session.Asked(work=words))
        return Answer(True, "aw · phiên này làm tiếp việc %s. Claude Code hỏi cho vào worktree thì bấm đồng ý." % words)
    if speaking._CODE_WORD.match(words) or words.lower().rstrip(".") in ("tiếp", "dừng", "tạm dừng", "huỷ việc", "hủy việc"):
        return Answer(False, "aw · CHƯA ghi: phiên này chưa ở việc nào. Gõ /aw <tên việc> trước, rồi gõ lại.\n\n" + screen(git))
    if len(words.split()) < speaking._SHORTEST and not words.endswith("."):
        return Answer(False, speaking._TOO_SHORT)
    git.exclude(".aw/")
    session.keep(git.root, said_by, session.Asked(words=words))
    return Answer(True, _KEPT)


def begin(console: Console, git: Git, name: str, target: Optional[str], from_branch: Optional[str], said_by: Optional[str]) -> int:
    """`aw start <name> --asked`, by the agent: the work of the words the person typed in its session. The hook of this
    checkout adds whose session it is, so words of another one cannot be taken, and a session without the hook gets none."""
    main = Git(work._main_worktree(git))
    asked = session.asked(main.root, said_by) if said_by else None
    if said_by is None or asked is None or not asked.words:
        raise Refused("phiên này không có lời giao việc nào đang giữ; người gõ `/aw <việc muốn làm>` ở phiên mở tại checkout chính %s" % main.root)
    target = target or main.run("branch", "--show-current").strip()
    if not target:
        raise Refused("checkout chính không đứng ở nhánh nào; hỏi người nhánh đích rồi thêm `--target <nhánh>`")
    tree = work.start(main, name, target, from_branch)
    session.bind(main.root, said_by, name, tree)
    console.write("đã tạo việc %s, nhánh `aw/%s`, nhánh đích `%s`" % (name, name, target))
    for note in work.target_notes(main, target):
        console.write(note)
    try:
        work.record_person_source(work.current(Git(tree)), console, asked.words)
        console.write("đã ghi lời người giao thành nguồn 1, đúng từng chữ")
    except Refused as e:  # the work is there, and the session is on it: the person says it again in it
        console.write("CHƯA ghi được lời người giao (%s); bảo họ gõ lại `/aw <việc muốn làm>` ở phiên này" % e)
    from aw.adapters import claude

    console.write(claude.entering(tree))
    return 0


def command(git: Git, name: str, words: str, typed: str, said_by: str = "") -> Answer:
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
            return _words(git, words, said_by)
        return Answer(False, screen(git))
    except Refused as e:
        return Answer(False, "aw · CHƯA ghi: %s" % e)
