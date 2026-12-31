"""What the person of an agent session does, through the functions of the terminal commands
(spec SP10 §5.2).

There is one way to leave a mark: those functions. `Reply` is the console that answers what they ask
with the words the person typed in the session, so nothing here builds a record.
"""

from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

from aw import approvals, closing, commands, directives, guard, journal, loop, notify, packages, proposed, publish, rules, spelled, sync, target, taskcmd, tasks
from aw.checks import Context, approval_of, approval_problem, implement
from aw.checks.design import DESIGN_FILE, is_high
from aw.checks.require import QUESTIONS_FILE, REQUIREMENTS_FILE
from aw.console import Console, Refused, require_human
from aw.contract import load_contract
from aw.formats import source_path
from aw.formats.directives import CANCEL, CHANGE, NEW_WORK, PAUSE, QUESTION, SOURCE
from aw.formats.read import HEAD, Item as Part
from aw.git import GitError
from aw.pending import MERGE, NEW_RULE, Item, Package, current, marked, named, place, render
from aw.pointers import shown
from aw.secrets import scan_secrets
from aw.state import write_atomic
from aw.store import APPROVALS_FILE, WorkDir
from aw.text import digest
from aw.work import Busy, drop_source, exclusive, has_source, record_person_source, worktree_of

VIA = "claude"  # the channel a mark says it came through; a mark made at the terminal names none
_ARTIFACTS = ("work-item", "requirements", "design", "review-report", "touched")
# the items written into a field of the person, with the value the package shows
_FIELDS = (("ALERT-", "Resolution"), ("FIND-", "Choice"))


class Unsure(Refused):
    """Not written yet: it undoes something, so the person types the same words once more."""


class Partly(Refused):
    """Some marks were written before the command failed."""


class Reply:
    """A console whose person has already spoken: `yes` to the mark, `answers` to the other questions,
    each once and in order. A question that was not foreseen is refused, so that nothing is made up."""

    def __init__(self, answers: Sequence[Tuple[str, str]] = (), mark: Optional[Mapping[str, str]] = None) -> None:
        self.said: List[str] = []
        self.mark = dict(mark or {})
        self._answers = list(answers)

    def interactive(self) -> bool:
        return True

    def write(self, text: str) -> None:
        self.said.append(text)

    def ask(self, prompt: str) -> str:
        if prompt == approvals.PROMPT:
            return "yes"
        if self._answers and prompt.startswith(self._answers[0][0]):
            return self._answers.pop(0)[1]
        raise Refused("engine gặp lời hỏi ngoài dự kiến, chưa ghi gì: %s" % prompt)

    def read_all(self, prompt: str) -> str:
        raise Refused("engine gặp lời hỏi ngoài dự kiến, chưa ghi gì: %s" % prompt)


def _named(idents: Sequence[str]) -> str:
    return ", ".join(idents) or "không có"


def _records(work: WorkDir) -> List[approvals.Record]:
    try:
        return approvals.load(work.path / APPROVALS_FILE)
    except Refused:
        return []


def _written(target: str) -> str:
    """A mark by the name the person knows it by."""
    head, _, tail = target.partition(":")
    if tail and head in ("review-report", "delivery"):
        return tail
    return head if tail == "choice" else target


def _partly(work: WorkDir, before: int, left: Sequence[str], error: Exception) -> Exception:
    """What to raise for `error`: itself while nothing was written, else what was written and what was not."""
    written = list(dict.fromkeys(_written(r.target) for r in _records(work)[before:]))
    if not written:
        return error
    journal.unexpected(error)
    if isinstance(error, Refused):
        why = str(error)
    else:  # what git says reads as it is; anything else is told by its kind too
        why = shown(str(error) if isinstance(error, GitError) else "%s: %s" % (type(error).__name__, error))
    return Partly(
        "%s. Đã ghi: %s. Chưa ghi: %s.\n     Gõ lại lệnh để ghi phần còn lại."
        % (" ".join(why.split()).rstrip("."), _named(written), _named([i for i in left if i not in written]))
    )


def _refuse_merged(work: WorkDir) -> None:
    if loop.is_merged(commands.build(work)):
        raise Refused("việc này đã merge. Muốn đổi thì mở việc mới.")


def _approve_one(work: WorkDir, item: Item, mark: Mapping[str, str], typed: str) -> str:
    """Record it as the commands of the terminal do. What came of it, for words of the person themselves; else `""`."""
    ident = item.id
    field = next((name for prefix, name in _FIELDS if ident.startswith(prefix)), None)
    if ident == "touched":
        parts = len(implement.unmarked(commands.build(work)))  # one question for each part
        commands.approve(Reply([("Duyệt riêng", "yes")] * parts, mark), work, ident)
    elif ident in _ARTIFACTS:
        commands.approve(Reply(mark=mark), work, ident)
    elif field is not None:
        commands.set_field(Reply(mark=mark), work, ident, field, item.default)
    elif ident == "release":
        commands.set_field(Reply(mark=mark), work, "head", "Release", item.default)
    elif ident == "accept":
        name = approvals.identity(work.git)["name"]
        commands.accept(Reply([("Tên người yêu cầu", name), ("> ", typed), ("> ", "")], mark), work)
    elif ident == "read-sensitive":
        name = approvals.identity(work.git)["name"]
        commands.read_sensitive(Reply([("Tên người đã đọc", name)], mark), work)
    else:
        said = commands.confirm(Reply(mark=mark), work, ident)
        return said if ident.startswith("DIR-") else ""
    return ""


def approve(work: WorkDir, package: Package, typed: str) -> str:
    """Record the person's approval of every item of `package`, in its order. `typed`: what they typed,
    word for word; it is kept with each mark. A refusal half way says what was written and what was not."""
    if not package.items:
        raise Refused("không có gì để duyệt")
    sync.refuse_while_merging(work)
    typed = commands._typed(typed, "lệnh")
    mark = {"via": VIA, "code": package.code, "words": typed}
    before = len(_records(work))
    items, said = [i for i in package.items if marked(i)], ""
    for n, item in enumerate(items):
        try:
            said = _approve_one(work, item, mark, typed)
        except Exception as e:  # noqa: BLE001 — what is written stays, so it is said
            raise _partly(work, before, [i.id for i in items[n:]], e) from None
    return said if said and package.needs_code else "đã duyệt gói %s" % package.code


# --- sending a package back ---------------------------------------------------------------------------


_NAMES_ONE = re.compile(r"(?i)(%s)\s*:\s*(.*)" % "|".join(commands.REJECTABLE), re.DOTALL)


def _approved(work: WorkDir) -> List[str]:
    """The artifacts that stand as the person, or a rule of theirs, approved them, the newest approval first."""
    ctx = commands.build(work)
    out: List[str] = []
    for found in reversed(approvals.by_time(ctx.records)):
        if found.kind not in ("approve", approvals.RULE) or found.target not in commands.REJECTABLE or found.target in out:
            continue
        if approval_of(ctx, found.target) is found and work.version(found.target) == found.digest:
            out.append(found.target)
    return out


def _which(work: WorkDir) -> Refused:
    """Nothing waits, so nothing says which approval is meant, and the newest may be another one (D-225)."""
    have = _approved(work)
    if not have:
        return Refused("không có gì để từ chối: không có gói nào đang chờ, và bạn chưa duyệt gì đang còn hiệu lực")
    more = "" if len(have) == 1 else "; hay thay `%s` bằng %s" % (have[0], ", ".join("`%s`" % a for a in have[1:]))
    return Refused("không có gói nào đang chờ. Muốn rút một dấu đã duyệt thì gõ rõ: /aw-reject %s: <lý do>%s" % (have[0], more))


def _sent_back(idents: List[str]) -> List[str]:
    """What rejecting a package is about: the artifact it is for, or each exception or dependency in it."""
    if "review-report" in idents or "read-sensitive" in idents:
        return ["review-report"]
    for name in ("requirements", "design", "work-item"):
        if name in idents:
            return [name]
    if all(i.startswith(("EXC-", "dep:", "DIR-")) for i in idents):
        return idents
    for prefix, name in (("DEC-", "design"), ("TSK-", "task-plan")):
        if all(i.startswith(prefix) for i in idents):
            return [name]
    raise Refused("không biết gói này trả về đâu; nói với agent điều bạn muốn đổi")


def reject(work: WorkDir, package: Optional[Package], reason: str, typed: str) -> str:
    """`/aw-reject <reason>`: send back what waits. `/aw-reject <artifact>: <reason>` names what to send back,
    whatever waits; when nothing waits it has to be named."""
    sync.refuse_while_merging(work)
    _refuse_merged(work)
    mark = {"via": VIA, "words": commands._typed(unicodedata.normalize("NFC", typed or reason), "lệnh")}
    reason = unicodedata.normalize("NFC", reason)
    named = _NAMES_ONE.fullmatch(reason.strip())
    if named is not None:
        artifact, why = named.group(1).lower(), named.group(2).strip()
        if not why:
            raise Refused("gõ: /aw-reject %s: <lý do>" % artifact)
        return commands.reject(Reply(mark=mark), work, artifact, why)
    if package is None or not (package.items or package.asks):
        raise _which(work)
    if not package.items:
        raise Refused("đang chờ lời của bạn, chưa có gì để từ chối; gõ: /aw %s <trả lời>" % package.asks[0].id)
    mark["code"] = package.code
    idents = [i.id for i in package.items if i.id == MERGE or marked(i)]
    if MERGE in idents and "rollback" not in idents:
        raise Refused(
            "chưa merge gì, và không merge khi bạn chưa gõ mã. Muốn sửa thay đổi thì gõ: /aw-reject review-report: <lý do>, "
            "hay nói với agent điều bạn muốn đổi"
        )
    if "release" in idents or "rollback" in idents:
        raise Refused(
            "phát hành và đường lui không từ chối được; gõ: /aw phát hành không: <lý do>, hay /aw phát hành có, "
            "hay bảo agent sửa đường lui"
        )
    before = len(_records(work))
    if "touched" in idents:
        parts = len(implement.unmarked(commands.build(work)))  # each part is asked, then why
        try:
            commands.approve(Reply([("Duyệt riêng", "no"), ("Lý do từ chối", reason)] * parts, mark), work, "touched")
        except Exception as e:  # noqa: BLE001
            raise _partly(work, before, ["touched"], e) from None
        return "đã từ chối %d phần bị đụng; agent gọi `aw next`" % parts
    targets, done = _sent_back(idents), []
    for n, target in enumerate(targets):
        try:
            done.append(commands.reject(Reply(mark=mark), work, target, reason))
        except Exception as e:  # noqa: BLE001
            raise _partly(work, before, targets[n:], e) from None
    return "; ".join(done)


# --- one item: `/aw <mã> <lời>` -----------------------------------------------------------------------

Action = Callable[[Dict[str, str]], str]  # given the mark, does it and says what was done

_CODE_WORD = re.compile(r"(?i)(Q|DEC|FIND|ALERT|CMT|OPS|TSK|REQ|DIR)-([0-9]{1,9})(?=[\s:]|$)")
# what starts a question, and what ends one of two words or more: such words are not written
_ASKS = ("tại sao", "vì sao", "giải thích")
_ASKED = ("gì", "vậy", "nào", "sao", "không", "chưa", "đâu")
_QUESTION = "chưa ghi gì: đọc như câu hỏi, agent trả lời. Là %s thì gõ lại, thêm dấu chấm ở cuối."
# agreement is said by approving, not by changing an item
_AGREE = ("ok", "oke", "okay", "duyệt", "đồng ý", "đúng", "đúng rồi", "giữ", "giữ nguyên", "được", "được rồi", "ổn", "ổn rồi", "tốt")
_SAME = ("giữ", "đúng", "như giả định")
_SENDS = "chưa ghi gì. Lời này sẽ TRẢ LẠI %s: “%s”. Đúng ý thì gõ lại y hệt; muốn duyệt thì gõ /aw-approve."


def _plain(text: str) -> str:
    """`text` as typed without the accents of Vietnamese."""
    flat = unicodedata.normalize("NFD", text.replace("đ", "d").replace("Đ", "D"))
    return "".join(c for c in flat if not unicodedata.combining(c))


def _one_of(said: str, words: Iterable[str]) -> bool:
    """`said` is one of `words`, typed with its accents or with none. Other accents make another word."""
    return any(said == word or said == _plain(word) for word in words)


def _either(word: str) -> str:
    """A pattern for `word` typed with its accents or with none."""
    return "(?:%s|%s)" % (word, _plain(word))
# artifact -> what the person calls it, the stage that makes it
_MADE = {"requirements": ("yêu cầu", "require"), "design": ("thiết kế", "design")}
# code -> (what the person says, the field, the value)
_VERBS: Dict[str, Tuple[Tuple[str, str, str], ...]] = {
    "FIND": (("sửa", "Choice", "fix"), ("bỏ qua", "Choice", "skip")),
    "ALERT": (("chính đáng", "Resolution", "legitimate"), ("không theo", "Resolution", "not-followed")),
    "CMT": (("sửa", "Decision", "fix"), ("trả lời", "Decision", "reply")),
    "OPS": (("việc mới", "Decision", "new-work"), ("hoàn tác", "Rollback", "yes"), ("không hoàn tác", "Rollback", "no")),
}
# code -> the word that carries a reason, the field, the value
_REASONED = {"CMT": ("bỏ qua", "Decision", "skip"), "OPS": ("bỏ", "Decision", "dismiss")}

# every command the person has at a terminal -> how they do it in a session
ROUTES: Dict[str, str] = {
    "approve": "/aw-approve",
    "approve design": "/aw-approve",
    "confirm": "/aw-approve",
    "reject": "/aw-reject <lý do>",
    "set": "/aw <mã> <lời>",
    "answer": "/aw Q-n <trả lời>",
    "choose": "/aw DEC-n <chữ> vì <lý do>",
    "continue": "/aw tiếp",
    "accept": "/aw-approve, hay /aw chấp nhận <tên>: <lời>",
    "task record": "/aw TSK-n <đã kiểm gì> | <thấy gì> | <vì sao không viết test>",
    "read-sensitive": "/aw-approve",
    "publish": "/aw-approve, rồi /aw tiếp",
    "merge": "/aw-approve <mã>",
    "source add": "/aw <lời>",
    "say": "/aw <lời>",
    "rule add": "/aw-rule <dòng>",
    "rule drop": "/aw-rule bỏ <số>",
}


def _set(work: WorkDir, owner: str, name: str, value: str) -> Action:
    return lambda mark: commands.set_field(Reply(mark=mark), work, owner, name, value)


def _answer(work: WorkDir, qid: str, words: str) -> Action:
    def act(mark: Dict[str, str]) -> str:
        answer, differs = words, "yes"
        if _one_of(words.lower().rstrip(". "), _SAME):
            doc = commands.build(work).parsed(QUESTIONS_FILE).doc
            item = doc.item(qid) if doc is not None else None
            if item is not None:  # without it, `answer` says there is no such question
                answer, differs = item.fields.get("Assumption", ""), "no"
        return commands.answer(Reply([("Câu trả lời", answer), ("Khác giả định", differs)], mark), work, qid)

    return act


def _drop_source(work: WorkDir, number: int) -> Action:
    def act(mark: Dict[str, str]) -> str:
        drop_source(work, number, by_person=True)
        return "đã bỏ nguồn %d" % number

    return act


def _record(work: WorkDir, tid: str, words: str) -> Action:
    parts = [p.strip() for p in words.split("|")]
    if len(parts) != 3 or not all(parts):
        raise Refused("gõ: /aw %s <đã kiểm gì> | <thấy gì> | <vì sao không viết test>" % tid)
    answers = [("> ", line) for part in parts for line in (part, "")]
    return lambda mark: taskcmd.record(Reply(answers, mark), work, tid)


def _choose(work: WorkDir, dec: str, letter: str, reason: str) -> Action:
    if not reason:
        raise Refused("gõ: /aw %s %s vì <lý do>" % (dec, letter))
    answers = [("Phương án bạn chọn", letter), ("lý do> ", reason), ("lý do> ", "")]
    return lambda mark: commands.choose(Reply(answers, mark), work, dec)


def _send_back(work: WorkDir, ident: str, rel: str, artifact: str, words: str) -> Action:
    """Other words about an item of an artifact: what the person wants changed in it."""
    doc = commands.build(work).parsed(rel).doc
    have = [i.id for i in doc.items if i.id.startswith(ident.split("-")[0] + "-")] if doc is not None else []
    if ident not in have:
        raise Refused("không có `%s`; đang có %s" % (ident, ", ".join(have) or "không có gì"))
    return lambda mark: commands.reject(Reply(mark=mark), work, artifact, "%s: %s" % (ident, words))


def _question(words: str) -> bool:
    """`words` read as a question, not as something to write (spec SP10 §5.4). A full stop says they are none."""
    low = words.lower()
    if low.endswith("."):
        return False
    said = low.split()
    if low.endswith("?") or low.startswith(_ASKS + tuple(map(_plain, _ASKS))) or said[:1] == ["sao"]:
        return True
    return len(said) > 1 and (_one_of(said[-1], _ASKED) or _one_of(" ".join(said[-2:]), ("đâu rồi",)))


def _unmerged(work: WorkDir, act: Action) -> Action:
    def checked(mark: Dict[str, str]) -> str:
        _refuse_merged(work)
        return act(mark)

    return checked


def _ask_first(work: WorkDir, ident: str, artifact: str) -> None:
    """Changing what was approved once code is being written undoes work: it is asked twice (spec SP10 §5.4)."""
    stages = load_contract().stage_ids()
    now = loop.current_stage(commands.factory(work))
    if now in stages and stages.index(now) >= stages.index(loop.STAGE_IMPLEMENT):
        name, stage = _MADE[artifact]
        raise Unsure(
            "chưa ghi gì. Việc đang ở %s. Đổi %s thì mất dấu duyệt %s và phải đi lại từ %s; task đã xong\n"
            "     có thể phải làm lại. Chắc thì gõ lại y hệt." % (now, ident, name, stage)
        )


def _change(work: WorkDir, ident: str, rel: str, artifact: str, words: str, again: bool) -> Action:
    """Send `artifact` back over `words` about `ident`, once they are typed a second time: words that only agreed
    must not end as a rejection under the person's name."""
    act = _send_back(work, ident, rel, artifact, words)  # says when there is no such item
    _refuse_merged(work)
    if not again:
        if artifact in _MADE:
            _ask_first(work, ident, artifact)  # while code is written: says what would be lost
        raise Unsure(_SENDS % (artifact, "%s: %s" % (ident, words)))
    return act


def _said(work: WorkDir, ident: str, words: str, again: bool) -> Optional[Action]:
    """`words` that say what to write in so many words: nothing to guess."""
    kind, low = ident.split("-")[0], words.lower().rstrip(". ")
    if kind in _VERBS:
        found = next(((name, value) for said, name, value in _VERBS[kind] if _one_of(low, (said,))), None)
        if found is None and kind in _REASONED:
            said, name, value = _REASONED[kind]
            reasoned = re.fullmatch("(?i)%s\\s*:\\s*(.+)" % _either(said), words)
            found = None if reasoned is None else (name, "%s: %s" % (value, reasoned.group(1)))
        if found is None:
            return None
        act = _set(work, ident, *found)
        return act if kind == "OPS" else _unmerged(work, act)  # production is watched after the merge
    if kind in ("REQ", "DEC") and _one_of(low, ("lưu bền", "không lưu bền")):
        return _unmerged(work, _set(work, ident, "Durable", "yes" if _one_of(low, ("lưu bền",)) else "no"))
    if kind == "TSK" and "|" in words:
        return _record(work, ident, words)
    chosen = re.fullmatch(r"(?is)([a-z])\s+(?:vì|vi)\s+(.+)", words) if kind == "DEC" else None
    if chosen is None or _one_of(chosen.group(2).lower().strip(" ."), _ASKED) or not is_high(commands.build(work)):
        return None
    _refuse_merged(work)
    if not again:
        _ask_first(work, ident, "design")
    return _choose(work, ident, chosen.group(1).upper(), chosen.group(2).strip())


def _say_again(work: WorkDir, ident: str, words: str) -> Action:
    """The person says more of what they meant: never read as a question, whatever it ends with."""
    if _one_of(words.lower().rstrip(". "), _AGREE):
        raise Refused("agent hiểu đúng thì bạn không phải gõ gì; gói đang chờ thì gõ /aw-approve. Hiểu sai thì nói rõ ý bạn")

    def act(mark: Dict[str, str]) -> str:
        source = directives.say_again(work, ident, words)
        said = "đã ghi thêm vào %s; agent đọc lại cả lời" % ident
        if source:
            said += ". Lời cũ vẫn là nguồn %d; muốn bỏ thì gõ /aw bỏ nguồn %d" % (source, source)
        return said + "."

    return _unmerged(work, act)


def _meant(work: WorkDir, ident: str, words: str, again: bool) -> Optional[Action]:
    """Other words about an item: what the person wants for it. None: the agent gets them."""
    kind, low = ident.split("-")[0], words.lower().rstrip(". ")
    if kind == "Q":
        return _answer(work, ident, words)
    if kind in _VERBS:
        offered = [said for said, _, _ in _VERBS[kind]]
        if kind in _REASONED:
            offered.append(_REASONED[kind][0] + ": <lý do>")
        raise Refused("`%s` nhận: %s" % (ident, ", ".join(offered)))
    if kind == "TSK":
        if tasks.status(commands.build(work), ident) == tasks.WAITING:
            return _record(work, ident, words)
        if loop.current_stage(commands.factory(work)) != "breakdown":
            return None
    if _one_of(low, _AGREE):
        raise Refused("muốn duyệt thì gõ /aw-approve; muốn đổi `%s` thì nói rõ đổi gì" % ident)
    if kind == "TSK":
        return _change(work, ident, "task-plan.md", "task-plan", words, again)
    if kind == "REQ":
        return _change(work, ident, REQUIREMENTS_FILE, "requirements", words, again)
    if is_high(commands.build(work)):
        letter = re.fullmatch(r"(?is)([a-z])(?:\s.*)?", words)
        if letter is None:
            return None
        raise Refused("gõ: /aw %s %s vì <lý do>" % (ident, letter.group(1).upper()))
    return _change(work, ident, DESIGN_FILE, "design", words, again)


def _go_on(work: WorkDir, mark: Dict[str, str]) -> str:
    """`/aw tiếp`: end what the engine counts or waits for, and at the wait for the merge finish the push."""
    done = commands.continue_(Reply([("Gõ yes để đặt lại", "yes")], mark), work)
    sent = commands.send(work, True)
    if not sent:
        return done
    return sent if done == commands.NOTHING_COUNTED else "%s. %s" % (done, sent)


def _just_write(work: WorkDir) -> Action:
    """`/aw cứ viết đi`: the assumptions stand as the answers of the person; asked nothing yet, nothing is asked first."""

    def act(mark: Dict[str, str]) -> str:
        ctx = commands.build(work)
        asked = loop.unanswered(ctx)
        for qid in asked:
            _answer(work, qid, _SAME[0])(mark)
        if asked:
            return "đã nhận giả định làm câu trả lời: %s. Agent viết tiếp." % ", ".join(asked)
        if ctx.work.version("requirements") is not None:
            return "không có câu hỏi nào đang chờ bạn; agent làm tiếp."
        loop.skip_interview(ctx)
        return "đã ghi: agent viết yêu cầu luôn, không hỏi trước."

    return _unmerged(work, act)


def _keyword(work: WorkDir, words: str) -> Optional[Action]:
    low = words.lower()
    if _one_of(low.rstrip(". "), ("cứ viết đi", "cứ viết")):
        return _just_write(work)
    found = re.fullmatch(r"(?i)%s\s+([0-9]{1,9})\.?" % _either("bỏ nguồn"), words)
    if found:
        return _unmerged(work, _drop_source(work, int(found.group(1))))
    if _one_of(low, ("tiếp",)):
        return lambda mark: _go_on(work, mark)
    for said, risk in (("rủi ro cao", "high"), ("rủi ro thường", "normal")):
        if _one_of(low, (said,)):
            return _unmerged(work, _set(work, HEAD, "Risk", risk))
    if _one_of(low, ("phát hành có",)):
        return _set(work, HEAD, "Release", "yes")
    found = re.fullmatch(r"(?i)%s\s*:\s*(.+)" % _either("phát hành không"), words)
    if found:
        return _set(work, HEAD, "Release", "no: " + found.group(1))
    found = re.fullmatch(r"(?i)%s\s+([0-9]\S*)" % _either("theo dõi"), words)
    if found:
        return _set(work, HEAD, "Window", found.group(1))
    found = re.fullmatch(r"(?i)%s\s+([^:]+):\s*(.+)" % _either("chấp nhận"), words)
    if found:
        answers = [("Tên người yêu cầu", found.group(1).strip()), ("> ", found.group(2)), ("> ", "")]
        return lambda mark: commands.accept(Reply(answers, mark), work)
    return None


def _mark(typed: str, via: str) -> Dict[str, str]:
    """What a mark says of how the word of the person came."""
    words = commands._typed(unicodedata.normalize("NFC", typed), "lệnh")
    return {"via": via, "words": words} if via else {"words": words}


def decide(work: WorkDir, words: str, typed: str, again: bool = False, via: str = VIA) -> Optional[str]:
    """`/aw <words>` as a decision of the person: what was done, or why nothing was when words about an item
    read as a question. None when the words are no decision (a directive in free words): the agent gets them.
    `again`: the person was just told what these words would undo, and typed them once more."""
    words = unicodedata.normalize("NFC", words).strip()
    found = _CODE_WORD.match(words)
    if found is None:
        act = _keyword(work, words)
    else:
        rest = words[found.end() :].lstrip(" \t:").strip()
        ident = "%s-%s" % (found.group(1).upper(), found.group(2))
        if not rest:
            return None
        if ident.startswith("DIR-"):
            act = _say_again(work, ident, rest)
        else:
            act = None if rest.endswith("?") else _said(work, ident, rest, again)
        if act is None:
            if _question(rest):
                return _QUESTION % ("câu trả lời" if ident.startswith("Q-") else "điều muốn đổi")
            act = _meant(work, ident, rest, again)
    if act is None:
        return None
    sync.refuse_while_merging(work)
    mark = _mark(typed or words, via)
    before = len(_records(work))
    try:
        return act(mark)
    except Exception as e:  # noqa: BLE001
        raise _partly(work, before, [], e) from None


# --- one command of the person, and the package at the end of a turn ------------------------------------


@dataclass(frozen=True)
class Answer:
    """`go_on`: the agent is called, and `text` (one line at most) is for the person. Otherwise what the
    person typed, or the end of the agent's turn, is stopped and `text` says why."""

    go_on: bool
    text: str


# The package the person saw last, and in which session. Ignored by git, and `aw guard` lets the agent
# write only its drafts.
_SHOWN = ".aw/person/%s.json"
_ASKED_TWICE = ".aw/person/%s.asked.json"  # the words that wait to be typed once more
_STEP = ".aw/person/%s.step.json"  # the step `aw next` last left to the person
_TOLD = ".aw/person/%s.told.json"  # the directives whose reading the person was told of
WAIT = 5.0  # a person waits less than a command of the agent: they can stop the agent and type again
_REPRINT = "In nguyên văn khối dưới đây trong một khối ```text, đặt ở cuối câu trả lời:\n\n%s"


def _shown_file(work: WorkDir) -> Path:
    return work.git.root / (_SHOWN % work.name)


def _remember(work: WorkDir, session: str, code: str) -> None:
    write_atomic(_shown_file(work), json.dumps({"format": 1, "session": session, "code": code}) + "\n")


def _shown(work: WorkDir) -> Optional[Tuple[str, str]]:
    """(session, code) of the package shown last; None when nothing readable says so."""
    try:
        data = json.loads(_shown_file(work).read_text(encoding="utf-8"))
        return (str(data["session"]), str(data["code"])) if data["format"] == 1 else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _drop(path: Path) -> None:
    try:
        path.unlink()
    except OSError:
        pass


def _forget(work: WorkDir) -> None:
    _drop(_shown_file(work))


def _take_asked(work: WorkDir) -> Optional[Tuple[str, str]]:
    """(session, command) waiting to be typed again. Any command of the person ends the wait."""
    path = work.git.root / (_ASKED_TWICE % work.name)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        found = (str(data["session"]), str(data["typed"])) if data["format"] == 1 else None
    except (OSError, ValueError, KeyError, TypeError):
        found = None
    _drop(path)
    return found


_PERSONS = ("human", "session")  # the steps kept: a person acts, or opens the session that does


def keep_step(work: WorkDir, step: loop.Step) -> None:
    """After `aw next`: keep the step that waits on the person. Some (a release, a review that cannot run) are
    found only by doing, so looking alone would say that nothing waits (spec SP10 §5.3)."""
    path = work.git.root / (_STEP % work.name)
    if step.kind not in _PERSONS:
        _drop(path)
        return
    data = {"format": 1, "key": guard._cache_key(work, work.git), "stage": step.stage, "text": step.text, "kind": step.kind}
    if step.kind == "session":
        data["items"] = list(step.items)  # which pass; what waits on the person themselves is not kept
    write_atomic(path, json.dumps(data, ensure_ascii=False) + "\n")


def _kept_step(work: WorkDir) -> Optional[loop.Step]:
    """The step kept, while the files of the work are as they were then. It holds no item: nothing can be
    approved from it."""
    try:
        data = json.loads((work.git.root / (_STEP % work.name)).read_text(encoding="utf-8"))
        if data["format"] != 1 or data["key"] != guard._cache_key(work, work.git):
            return None
        kind = str(data.get("kind", "human"))
        items = [str(i) for i in data.get("items", [])] if kind == "session" else []
        return loop.Step(str(data["stage"]), kind if kind in _PERSONS else "human", items, str(data["text"]))
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _look(work: WorkDir) -> Tuple[Optional[Package], Optional[loop.Step]]:
    """(what waits on the person, the step): the step as it is, or else the one `aw next` last found."""
    with work.frozen(), work.git.frozen():  # nothing below writes: files and refs are read once, not once per check
        ctx = commands.build(work)
        try:
            step = loop.peek(lambda: ctx)
        except loop.NotImplementedStage:
            return None, None
        if step.kind not in ("human", "stuck", "session"):
            step = _kept_step(work) or step
        return current(ctx, step), step


def waiting(work: WorkDir) -> Optional[Package]:
    """What waits on the person: a rule they asked for first, then the package of the step."""
    return proposed.waiting(work) or _look(work)[0]


def screen(work: WorkDir, package: Package) -> str:
    """The package as it is shown: what `aw show --package` prints is what the end of a turn compares."""
    return spelled.text(render(package), work.git.root)


def _show(work: WorkDir, package: Package, session: str) -> str:
    _remember(work, session, package.code)
    return screen(work, package)


def _where(work: WorkDir, step: Optional[loop.Step]) -> Answer:
    """`/aw` while nothing waits on the person: where the work is and whose turn it is (D-225)."""
    if step is None:
        return Answer(True, "")
    if step.kind == "done":
        rest = closing.left(commands.build(work))
        return Answer(False, "\n".join([_DONE, *([closing.REST] + ["  - " + line for line in rest] if rest else []), _NEW]))
    if step.kind in loop.SAID:
        return Answer(step.kind == "directive", "aw · " + _held(work, step))
    turn = "agent đang sửa chỗ máy hay bước chấm báo" if step.kind == "fix" else "tới lượt agent"
    return Answer(True, "aw · %s: %s. Bạn chưa phải làm gì; agent làm tiếp." % (place(step.stage), turn))


def _held(work: WorkDir, step: loop.Step) -> str:
    """Where a work stands that the words of the person hold."""
    if step.kind == "directive":
        return "%s: agent đọc lời bạn (%s) rồi làm tiếp. Bạn chưa phải làm gì." % (place(step.stage), ", ".join(step.items))
    ctx = commands.build(work)
    if step.kind == "paused":
        return "việc đang tạm dừng: “%s”. Gõ /aw tiếp để chạy tiếp." % shown(directives.paused(ctx) or "")
    over = directives.ending(ctx)
    return "việc này đã huỷ: “%s”. Nhánh, hồ sơ và worktree còn nguyên; muốn làm tiếp thì gõ /aw tiếp." % (shown(directives.cited(over)) if over else "")


def _not_now(work: WorkDir, step: loop.Step) -> str:
    """Why nothing is approved or sent back while the words of the person come first."""
    if step.kind == "directive":
        return "lời bạn vừa nói (%s) chưa được xử lý. Gõ /aw để agent đọc lời đó trước, rồi trình lại." % ", ".join(step.items)
    return _held(work, step)


def _one_line(text: str) -> str:
    return " ".join(text.split("\n"))


def _returned(work: WorkDir) -> Optional[Tuple[str, str, Package]]:
    """(artifact, reason, package) of a rejection that holds the stage while the rejected files are unchanged:
    the person may approve that very version after all."""
    ctx = commands.build(work)
    stage = loop.current_stage(commands.factory(work))
    for artifact in loop.outputs(ctx, stage):
        if artifact not in commands.APPROVABLE:
            continue
        newest = approval_of(ctx, artifact)
        if newest is not None and newest.kind == "reject" and newest.digest == ctx.work.version(artifact):
            package = current(ctx, loop.Step(stage, "human", [artifact], ""))
            if package is not None and package.items:
                reason = " ".join(packages.shown_text(newest.note or "(không ghi lý do)").split())
                return artifact, reason, package
    return None


def _unseen(work: WorkDir, package: Package, session: str) -> str:
    """Why `/aw-approve` without a code does not say which package is meant: only what this person has just seen."""
    seen = _shown(work)
    if seen is None or not session or seen[0] != session:
        return "gói này chưa hiện trong phiên này"
    if seen[1] != package.code:
        return "nội dung đã đổi từ lúc bạn xem"
    return "gói này luôn cần gõ mã" if package.needs_code else ""


def _on_rule_waiting(work: WorkDir, rule: Package, code: str, typed: str, session: str) -> Optional[Answer]:
    """`/aw-approve` while a rule waits; None when the code names the package of the step."""
    why = ""
    if code.upper() != rule.code:
        step = _look(work)[0]
        other = step if step is not None and step.items else None
        if code and other is not None and code.upper() == other.code:
            return None
        if other is not None:
            why = "mã %s không phải của cái nào đang chờ" % code if code else "hai thứ cùng chờ bạn, gõ kèm mã của cái bạn muốn duyệt"
            both = "  /aw-approve %s   luật mới\n  /aw-approve %s   gói ở %s" % (rule.code, other.code, place(other.stage))
            return Answer(False, "aw · CHƯA duyệt: %s\n%s\n\n%s\n\n%s" % (why, both, screen(work, rule), screen(work, other)))
        why = "mã %s không phải của luật đang chờ" % code if code else _unseen(work, rule, session)
    if why:
        return Answer(False, "aw · CHƯA duyệt: %s\n\n%s" % (why, _show(work, rule, session)))
    done = proposed.approve(work, {"via": VIA, "code": rule.code, "words": commands._typed(typed, "lệnh")})
    _forget(work)
    return Answer(True, "aw · " + _one_line(done))


def _on_approve(work: WorkDir, words: str, typed: str, session: str) -> Answer:
    code = commands._typed(words, "mã") if words else ""
    rule = proposed.waiting(work)
    answer = _on_rule_waiting(work, rule, code, typed, session) if rule is not None else None
    if answer is not None:
        return answer
    package, step = _look(work)
    if step is not None and step.kind in loop.SAID:
        return Answer(False, "aw · CHƯA duyệt: " + _not_now(work, step))
    if package is None or not package.items:
        returned = _returned(work)
        if returned is not None:
            artifact, reason, back = returned
            if code.upper() == back.code:  # only with the code: this may be another session, or much later
                done = approve(work, back, typed)
                _forget(work)
                return Answer(True, "aw · " + done)
            said = "bạn đã trả lại %s: “%s”. Bản đó chưa đổi; vẫn muốn duyệt thì gõ /aw-approve %s"
            return Answer(False, "aw · " + said % (artifact, reason, back.code))
        more = "" if package is None else "; gõ /aw để xem việc đang cần"
        return Answer(False, "aw · không có gì chờ bạn duyệt" + more)
    if code:
        why = "mã %s không phải của gói đang chờ" % code if code.upper() != package.code else ""
    else:
        why = _unseen(work, package, session)
    if why:
        return Answer(False, "aw · CHƯA duyệt: %s\n\n%s" % (why, _show(work, package, session)))
    wanted = next((i.digest for i in package.items if i.id == MERGE), None)
    done = approve(work, package, typed) if wanted is None or any(marked(i) for i in package.items) else ""
    _forget(work)  # what comes next has not been shown
    if wanted is not None:
        return _merged(work, commands.merge_now(work, wanted, package.code, commands._typed(typed, "lệnh")), done, session)
    if directives.cancelled(commands.build(work)):
        return Answer(False, "aw · %s." % _one_line(done).rstrip("."))
    sent = commands.send(work, False) if any(i.id == "rollback" for i in package.items) else ""
    return Answer(True, "aw · " + (_one_line("%s. %s" % (done, sent)) if sent else done))


def _merged(work: WorkDir, why: Optional[str], done: str, session: str) -> Answer:
    """What the merge came to. One that failed is not tried again: the package is shown anew, for a new decision."""
    first = "aw · %s. " % done if done else "aw · "
    ctx = commands.build(work)
    if why is None:
        return Answer(True, first + "Đã merge vào `%s`. Agent ghi kết quả." % shown(target.name(ctx) or ""))
    said = first + "CHƯA merge: " + _one_line(why)
    step = loop.peek(lambda: ctx)
    package = current(ctx, step)
    return Answer(True, said) if package is None else Answer(False, "%s\n\n%s" % (said, _show(work, package, session)))


def _on_reject(work: WorkDir, words: str, typed: str) -> Answer:
    rule = proposed.waiting(work)
    if rule is not None and _NAMES_ONE.match(words) is None:
        proposed.forget(work)
        _forget(work)
        step = _look(work)[0]
        more = " Gói ở %s vẫn chờ bạn: gõ /aw để xem." % place(step.stage) if step is not None and step.items else ""
        return Answer(False, "aw · đã bỏ luật đang trình, không luật nào được đặt.%s" % more)
    if not words:
        raise Refused("gõ: /aw-reject <lý do>")
    package, now = _look(work)
    if now is not None and now.kind in loop.SAID and _NAMES_ONE.match(words) is None:
        raise Refused(_not_now(work, now))
    done = reject(work, package, words, typed)
    _forget(work)
    return Answer(True, "aw · " + _one_line(done))


_DONE = "aw · việc này đã xong."
_NEW = "Việc mới: gõ /aw <việc bạn muốn> ở phiên mở tại checkout chính."
_NO_SOURCE = "aw · việc chưa có nguồn. Gõ /aw <việc bạn muốn>: engine ghi đúng chữ bạn gõ, rồi agent làm tiếp."
_NOT_ASKED = "aw · chưa ghi gì: đọc như câu hỏi, agent trả lời. Là việc muốn giao thì gõ lại, thêm dấu chấm ở cuối."
_TOO_SHORT = "aw · chưa ghi gì: lời ngắn quá để làm nguồn. Đúng là việc bạn muốn thì gõ lại, thêm dấu chấm ở cuối."
_ONLY_SENT = "aw · chưa ghi: lời ngắn quá để là chỉ đạo, chỉ gửi cho agent. Là chỉ đạo thì gõ lại, thêm dấu chấm ở cuối."
_WHILE_MERGING = "aw · chưa ghi: đang gộp nhánh đích dở, lời này chỉ gửi cho agent."
_BEHIND = " PR đang mở chưa biết điều này: đừng merge nó lúc này."
_BRANCH_BEHIND = " Nhánh ở origin chưa biết điều này: có PR thì đừng merge lúc này."
_NEXT_TO_READ = " Agent xem nó đụng gì rồi mới làm tiếp."
_RESTS = " Việc đang tạm dừng nên chưa ai đọc; gõ /aw tiếp để chạy tiếp."
_OVER = "việc này đã huỷ. Muốn làm tiếp thì gõ /aw tiếp, rồi nói lại."
_A_WORK = re.compile(r"\d{4}-\d{2}-\d{2}-[a-z0-9-]+")
_SHORTEST = 3  # words; fewer are taken for chat, not for what the person wants done
_MASKED = "[redacted: pii]"


def _words(work: WorkDir, words: str) -> Answer:
    """`/aw <words>` that open with no code and decide nothing: the person's own account of what they want. Until
    the work item is approved it is kept as a source of theirs (spec SP10 §5.4, D-220), then as a directive."""
    words = unicodedata.normalize("NFC", words).strip()
    if _question(words):
        return Answer(True, _NOT_ASKED)
    if approval_problem(commands.build(work), "work-item") is None:
        return _directive(work, words)
    if len(words.split()) < _SHORTEST and not words.endswith("."):
        return Answer(False, _TOO_SHORT)
    sync.refuse_while_merging(work)
    package = waiting(work)
    shown_before = package is not None and bool(package.items)
    console = Reply()
    number = record_person_source(work, console, words)
    if shown_before:
        _forget(work)  # what was shown does not hold this source
    kept = [line.lstrip("> ") for line in (work.read(source_path(number)) or "").splitlines() if line.startswith(">")]
    stored = " ".join(kept)
    if _MASKED in stored:
        said = "đã ghi nguồn %d, đã che dữ liệu cá nhân. Chữ đã lưu: “%s”" % (number, stored)
    elif number == 1:
        said = "đã ghi lời bạn thành nguồn 1, đúng từng chữ."
    else:
        said = "đã ghi thêm nguồn %d, đúng từng chữ." % number
        said += " Gói cũ hết hiệu lực, agent trình gói mới." if shown_before else ""
    return Answer(True, _one_line(" ".join(["aw · " + said, *console.said])))


def _behind(ctx: Context) -> str:
    """The gate of a pull request reads what is on `origin`, where words of the person never go on their own."""
    return _BEHIND if publish.opened(ctx) is not None else _BRANCH_BEHIND if publish.out(ctx) else ""


def _directive(work: WorkDir, words: str) -> Answer:
    """Words said of a work whose scope is approved: `DIR-n`, which the agent reads before it does anything else."""
    if work.git.merging():
        return Answer(True, _WHILE_MERGING)
    if len(words.split()) < _SHORTEST and not words.endswith("."):
        return Answer(True, _ONLY_SENT)
    _refuse_merged(work)
    before = commands.build(work)
    if directives.cancelled(before):
        raise Refused(_OVER)
    ident = "DIR-%d" % directives.add(work, words)
    _forget(work)  # these words come before what was shown
    kept = directives.item(commands.build(work), ident)
    stored = " ".join(directives.words(kept).split()) if kept is not None else ""
    said = "aw · đã ghi lời bạn (%s)" % ident
    said += ", đã che dữ liệu cá nhân. Chữ đã lưu: “%s”." % stored if _MASKED in stored else "."
    rests = directives.paused(before) is not None
    return Answer(not rests, said + (_RESTS if rests else _NEXT_TO_READ) + _behind(before))


_REST = re.compile(r"(?i)(?:%s)(?:\s*:\s*(.+))?" % "|".join(map(_either, ("dừng", "tạm dừng", "dừng lại"))), re.DOTALL)
_CANCEL = re.compile(r"(?i)(?:huỷ|hủy|huy)\s+(?:việc|viec)(?:\s*:\s*(.+))?\.?", re.DOTALL)


def _order(work: WorkDir, words: str, typed: str, session: str, again: bool, via: str) -> Optional[Answer]:
    """What the engine understands without the agent: let the work rest, end it, or take the ending back."""
    rest, over = _REST.fullmatch(words.rstrip(".")), _CANCEL.fullmatch(words)
    on = _one_of(words.lower().rstrip(". "), ("tiếp",))
    if not on and rest is None and over is None:
        return None
    ended = directives.ending(commands.build(work))
    if on:
        if ended is None:
            return None  # what `/aw tiếp` does otherwise
        if not again:
            raise Unsure("chưa ghi gì. Việc này đã huỷ; làm tiếp thì lệnh huỷ bị rút. Chắc thì gõ lại y hệt.")
        done = commands.reject(Reply(mark=_mark(typed or words, via)), work, ended.id, "làm tiếp")
        return Answer(True, "aw · " + _one_line(done))
    sync.refuse_while_merging(work)
    _refuse_merged(work)
    if ended is not None:
        raise Refused(_OVER)
    _forget(work)
    if rest is not None:
        directives.pause(work, rest.group(1) or words)
        return Answer(False, "aw · việc tạm dừng, agent không làm gì thêm. Gõ /aw tiếp để chạy tiếp." + _behind(commands.build(work)))
    ctx = commands.build(work)
    waits = directives.opened(ctx)
    if waits is None or not directives.ends(ctx, waits):
        ident = "DIR-%d" % directives.add(work, words)
        directives.classify(work, ident, CANCEL, [], "")
        _know(work, [_key(i) for i in directives.readings(work) if i.id == ident])  # they said so themselves
    package = _look(work)[0]
    assert package is not None
    return Answer(False, _show(work, package, session))


_TAKE_BACK = re.compile(r"(?:bo|thu hoi)(?: luat)? ([1-9][0-9]{0,5})\.?")
_KEPT_FOR_A_RULE = "aw · đã giữ nguyên văn lời bạn, chưa có luật nào. Agent viết nó thành luật rồi trình bạn duyệt."
_ASKED_ABOUT_RULES = "aw · chưa ghi gì: đọc như câu hỏi, agent trả lời. Là luật muốn đặt thì gõ lại, bỏ dấu hỏi."


def _on_rule(work: WorkDir, words: str, session: str) -> Answer:
    """`/aw-rule`: the rules; `/aw-rule bỏ <n>`: take one back, at once; anything else is a rule to propose."""
    words = " ".join(unicodedata.normalize("NFC", words).split())
    if not words:
        return Answer(False, "aw · " + rules.listing(work.git))
    back = _TAKE_BACK.fullmatch(_plain(words.lower()))
    if back is not None:
        rule, why = rules.drop(work.git, int(back.group(1)), approvals.identity(work.git))
        return Answer(False, "aw · " + rules.dropped_as(rule, why))
    if words.endswith("?"):
        return Answer(True, _ASKED_ABOUT_RULES)
    _forget(work)  # what was shown is not what waits first any more
    if not proposed.keep(work, words):
        return Answer(True, _KEPT_FOR_A_RULE)
    package = proposed.waiting(work)
    assert package is not None
    return Answer(False, _show(work, package, session))


def _on_aw(work: WorkDir, words: str, typed: str, session: str, asked: Optional[Tuple[str, str]], via: str = VIA) -> Answer:
    if words == work.name:
        words = ""
    elif _A_WORK.fullmatch(words) and words in worktree_of(work.git):
        raise Refused("phiên này đang làm việc `%s`. Muốn làm `%s` cùng lúc thì mở phiên khác ở checkout chính rồi gõ /aw %s" % (work.name, words, words))
    if words:
        again = asked == (session, typed)
        try:
            ordered = _order(work, unicodedata.normalize("NFC", words).strip(), typed, session, again, via)
            if ordered is not None:
                return ordered
            now = loop.held_by_words(commands.factory(work))
            if now is not None and now.kind == "cancelled" and not _question(words):
                raise Refused(_OVER)
            done = decide(work, words, typed, again, via)
        except Unsure:
            data = {"format": 1, "session": session, "typed": typed}
            write_atomic(work.git.root / (_ASKED_TWICE % work.name), json.dumps(data, ensure_ascii=False) + "\n")
            raise
        if done is None and not _CODE_WORD.match(unicodedata.normalize("NFC", words)):
            return _words(work, words)
        return Answer(True, "" if done is None else "aw · " + _one_line(done))
    rule = proposed.waiting(work)
    if rule is not None:
        return Answer(False, _show(work, rule, session))
    package, step = _look(work)
    if package is None:
        if not has_source(work):
            return Answer(False, _NO_SOURCE)
        return _where(work, step)
    return Answer(False, _show(work, package, session))


def command(work: WorkDir, name: str, words: str, typed: str, session: str) -> Answer:
    """`/aw`, `/aw-approve`, `/aw-reject` or `/aw-rule` as the person typed it (spec SP10 §5.2)."""
    words = words.strip()
    if scan_secrets(typed) or scan_secrets(words):  # before the agent sees it
        return Answer(False, "aw · CHƯA ghi: lệnh giống một secret nên không ghi (không in lại)")
    try:
        with exclusive(work, WAIT):
            asked = _take_asked(work)
            if name == "aw-approve":
                return _on_approve(work, words, typed, session)
            if name == "aw-reject":
                return _on_reject(work, words, typed)
            if name == "aw-rule":
                return _on_rule(work, words, session)
            return _on_aw(work, words, typed, session, asked)
    except Busy:
        return Answer(False, "aw · CHƯA ghi: agent đang chạy một lệnh. Bấm Esc rồi gõ lại: %s" % typed)
    except Partly as e:
        return Answer(False, "aw · CHƯA ghi hết: %s" % e)
    except Unsure as e:  # its message says itself that nothing was written yet
        return Answer(False, "aw · %s" % e)
    except Refused as e:
        return Answer(False, "aw · CHƯA ghi: %s" % e)


_AT_TERMINAL = "terminal"  # the session of `aw say`
# what `/aw` says of words it leaves to the agent; at a terminal no agent hears them
_NOBODY_HEARD = {
    _NOT_ASKED: "chưa ghi gì: đọc như câu hỏi. Hỏi thì hỏi thẳng agent của bạn; là điều muốn đổi thì gõ lại, thêm dấu chấm ở cuối.",
    _ONLY_SENT: "chưa ghi gì: lời ngắn quá để là chỉ đạo. Là chỉ đạo thì gõ lại, thêm dấu chấm ở cuối.",
    _WHILE_MERGING: "chưa ghi gì: đang gộp nhánh đích dở. Nói thẳng với agent của bạn, hay gõ lại khi gộp xong.",
}


def say(console: Console, work: WorkDir, words: str) -> str:
    """`aw say <words>`: what `/aw <words>` does, for a person whose agent is not Claude Code."""
    require_human(console)
    approvals.identity(work.git)
    words = words.strip()
    if scan_secrets(words):
        raise Refused("lời giống một secret nên không ghi (không in lại)")
    console.write("Lời của bạn: “%s”" % packages.shown_text(words))
    approvals.confirm(console, work.git)
    found = _on_aw(work, words, "aw say %s" % words, _AT_TERMINAL, _take_asked(work), via="")
    out = _NOBODY_HEARD.get(found.text, found.text.replace("/aw ", "aw say ")) or "chưa ghi gì; nói với agent"
    package = _look(work)[0]
    if package is not None and package.items and package.items[0].id.startswith("DIR-") and marked(package.items[0]):
        out += "\nỞ terminal: " + directives.how(commands.build(work), package.items[0].id)
    return out


# what the agent took the words for, as the person is told; `%s` is what they touch
_TAKEN_FOR = {
    QUESTION: "là câu hỏi, không đổi gì",
    CHANGE: "là đổi ý, đụng %s",
    SOURCE: "là một nguồn mới của việc",
    PAUSE: "là cho việc tạm dừng",
    CANCEL: "là huỷ việc",
    NEW_WORK: "là một việc khác, không làm ở đây",
}


def _key(item: Part) -> str:
    """One reading of a directive, of the words as they were then."""
    return " ".join([item.id, digest(item.body)[7:19], directives.as_read(item)])


def _known(work: WorkDir) -> List[str]:
    """The readings the person was told of."""
    try:
        data = json.loads((work.git.root / (_TOLD % work.name)).read_text(encoding="utf-8"))
        return [str(k) for k in data["read"]] if data["format"] == 1 else []
    except (OSError, ValueError, KeyError, TypeError):
        return []


def _know(work: WorkDir, keys: Sequence[str]) -> None:
    write_atomic(work.git.root / (_TOLD % work.name), json.dumps({"format": 1, "read": [*_known(work), *keys]}, ensure_ascii=False) + "\n")


def _told(work: WorkDir) -> List[str]:
    """What the agent took the words of the person for, one line for each reading they were not told of yet; and what
    it left as it is where the rest did change, for no package tells of that. From then on they were."""
    known, lines, keys = _known(work), [], []
    for item in directives.readings(work):
        if _key(item) not in known:
            keys.append(_key(item))
            said = _TAKEN_FOR[directives.meaning(item)]
            said = said % named(directives.on(item)) if "%s" in said else said
            if directives.still(item):
                line = "aw · vẫn hiểu lời bạn (%s) %s, như trước khi bạn nói lại. Không đúng thì gõ: /aw %s <nói lại>"
            else:
                line = "aw · hiểu lời bạn (%s) %s. Không đúng thì gõ: /aw %s <nói lại>"
            lines.append(line % (item.id, said, item.id))
        same = directives.as_is(item)
        key = " ".join([_key(item), "=", *same])
        seen = [a for a in directives.touched(item) if a not in same and a != "task-plan"]  # a plan alone: they are asked
        if same and seen and key not in known:
            keys.append(key)
            lines.append("aw · theo lời bạn (%s), agent giữ nguyên %s: thấy không phải đổi gì ở đó. Không đúng thì gõ: /aw <phải đổi gì>" % (item.id, named(same)))
    if keys:
        _know(work, keys)
    return lines


def _lines_of(text: str) -> List[str]:
    """`text` as compared: whole lines, no trailing spaces, no blank lines around."""
    lines = "\n".join(line.rstrip() for line in unicodedata.normalize("NFC", text).split("\n"))
    return lines.strip("\n").split("\n")


def _printed(last: str, text: str) -> bool:
    """`last` ends with `text` word for word, in a block that nothing before it hides (spec SP10 §5.3)."""
    got, want = _lines_of(last), _lines_of(text)
    head, block = got[: -len(want) - 2], got[-len(want) - 2 :]
    if block[1:-1] != want or block[0] not in ("```text", "```") or block[-1] != "```":
        return False
    before = "\n".join(head)
    return before.rfind("<!--") <= before.rfind("-->")  # no comment left open


_UNREAD = "Người vừa nói thêm (%s) mà chưa ai đọc. Chạy `aw next`, xếp loại lời đó bằng `aw directive`, rồi làm theo trước khi dừng."
_STILL_UNREAD = "aw · agent dừng mà chưa đọc lời bạn (%s). Gõ /aw để nó đọc rồi làm tiếp."


def stop(work: WorkDir, last: str, again: bool, session: str) -> Optional[Answer]:
    """The agent ends its turn with `last` as its answer. None: let it. While something waits on the person,
    the answer must end with the package word for word; it is asked for once (`again`: it was already). When the
    turn does end, the person is told what their words were taken for, each reading once."""
    found = _ending(work, last, again, session)
    if found is not None and not found.go_on:
        return found
    told = _told(work)
    return Answer(True, "\n".join([*told, *([found.text] if found is not None else [])])) if told else found


def _ending(work: WorkDir, last: str, again: bool, session: str) -> Optional[Answer]:
    package = proposed.waiting(work)
    if package is None:
        cached = guard._cached_step(work.git, guard._cache_key(work, work.git))
        if cached is not None and cached["why"] is None and _kept_step(work) is None:
            return None
        package, step = _look(work)
        if step is not None and step.kind == "directive":
            said = ", ".join(step.items)
            return Answer(True, _STILL_UNREAD % said) if again else Answer(False, _UNREAD % said)
    if package is None:
        return None
    text = screen(work, package)
    if _printed(last, text):
        _remember(work, session, package.code)
        broken = notify.tell(work, package)
        return Answer(True, broken) if broken else None
    if not again:
        return Answer(False, _REPRINT % text)
    broken = notify.tell(work, package)
    more = "\n" + broken if broken else ""
    signs = ["aw · %s" % package.work, NEW_RULE, "CHỜ BẠN DUYỆT", "CẦN LỜI CỦA BẠN", "CẦN BẠN LÀM"]
    if any(sign in last for sign in signs + (["Mã %s" % package.code] if package.code else [])):
        code = " " + package.code if package.items else ""
        return Answer(True, "aw · agent in không đúng gói%s: đừng dựa vào khối nó vừa in. Gõ /aw để xem gói thật.%s" % (code, more))
    named = "gói %s đang chờ bạn" % package.code if package.items else "đang chờ bạn"
    return Answer(True, "aw · %s; gõ /aw để xem%s" % (named, more))

