"""What the person of an agent session does, through the functions of the terminal commands
(spec SP10 §5.2).

There is one way to leave a mark: those functions. `Reply` is the console that answers what they ask
with the words the person typed in the session, so nothing here builds a record.
"""

from __future__ import annotations

from typing import List, Mapping, Optional, Sequence, Tuple

from aw import approvals, commands
from aw.checks import implement
from aw.console import Refused
from aw.pending import Item, Package
from aw.store import WorkDir

VIA = "claude"  # the channel a mark says it came through
_ARTIFACTS = ("work-item", "requirements", "design", "review-report", "touched")
# the items written into a field of the person, with the value the package shows
_FIELDS = (("ALERT-", "Resolution"), ("FIND-", "Choice"))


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
    return ", ".join("`%s`" % i for i in idents) or "không có"


def _approve_one(work: WorkDir, item: Item, mark: Mapping[str, str], typed: str) -> None:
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
        commands.confirm(Reply(mark=mark), work, ident)


def approve(work: WorkDir, package: Package, typed: str) -> str:
    """Record the person's approval of every item of `package`, in its order. `typed`: what they typed,
    word for word; it is kept with each mark. A refusal half way says what was written and what was not."""
    if not package.items:
        raise Refused("không có gì để duyệt")
    typed = commands._typed(typed, "lệnh")
    mark = {"via": VIA, "code": package.code, "words": typed}
    for n, item in enumerate(package.items):
        try:
            _approve_one(work, item, mark, typed)
        except Refused as e:
            idents = [i.id for i in package.items]
            raise Refused("%s\nđã ghi: %s; chưa ghi: %s" % (e, _named(idents[:n]), _named(idents[n:]))) from None
    return "đã duyệt gói %s" % package.code
