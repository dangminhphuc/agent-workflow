"""The merge of a work, done inside the command the person just typed (spec SP10 §5.6).

Never by itself: nothing kept here is read to merge later, and only `commands.merge` calls `run`. The commit that is
pushed holds the files the approved report reviewed, on top of the very head of the target the person was shown. Nothing
is forced, no hook of the repo runs, and a protected target stays protected: its server refuses, and the person reads why.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Tuple

from aw import journal, merged, publish, review, target
from aw.checks import Context
from aw.formats.declaration import MERGE_WITH_GIT
from aw.git import GitError
from aw.pointers import shown
from aw.secrets import scan_secrets
from aw.state import write_atomic
from aw.text import digest, parted

FORMAT = "aw-merge/1"
WAITS = (0.0, 1.0, 2.0)  # seconds before each look for a merge that a command says it did
_KEPT = ".aw/merge/%s.json"


@dataclass(frozen=True)
class Plan:
    """What a merge would do: all of it is in the package the person approves."""

    way: str  # `git`, or the declared command
    version: str  # of the change (`Git.change_version`) the approved report reviewed
    target: str  # the branch, as `main`
    head: str  # its commit on `origin`, as of the last fetch
    url: Optional[str]  # of the pull request, when there is one


@dataclass(frozen=True)
class Kept:
    """A merge by the engine: the commit, and the words of the person it was done in."""

    commit: str
    code: str
    words: str


# --- what would be done ----------------------------------------------------------------------------------


def declared(ctx: Context) -> Optional[str]:
    """`Merge` of `## Pull request`; None too while a part of the declaration is not approved."""
    if ctx.declaration is None or ctx.declaration.unapproved_parts:
        return None
    return ctx.declaration.declaration.merge()


def _entry(ctx: Context) -> Optional[Tuple[str, str]]:
    """(the commit, the version of the change) of the approved report."""
    number = review.approved(ctx)
    entry = review.rounds(ctx).get(str(number)) if number is not None else None
    if not isinstance(entry, dict):
        return None
    commit, version = entry.get("commit"), entry.get("change_version")
    return (commit, version) if isinstance(commit, str) and isinstance(version, str) else None


def planned(ctx: Context) -> Optional[Plan]:
    """The merge the engine could do now; None when nothing is declared, there is no `origin`, no report is approved, or
    the pull request that is to be opened first is not there as reviewed. Asks nothing of the network: `head` is what
    the last fetch found."""
    way, entry, name = declared(ctx), _entry(ctx), target.name(ctx)
    if way is None or entry is None or name is None or not ctx.git.has_origin():
        return None
    head = ctx.git.head("refs/remotes/origin/" + name)
    if head is None:
        return None
    opened = publish.kept(ctx)
    if publish.command(ctx) is not None and (opened is None or opened.url is None or opened.problem):
        return None
    return Plan(way, entry[1], name, head, opened.url if opened is not None else None)


def digest_of(plan: Plan) -> str:
    return digest(json.dumps([plan.way, plan.version, plan.target, plan.head, plan.url], ensure_ascii=False))


# --- what is kept ----------------------------------------------------------------------------------------


def _file(ctx: Context) -> Path:
    return ctx.git.root / (_KEPT % ctx.work.name)


def kept(ctx: Context) -> Optional[Kept]:
    """The merge the engine did, or tried without an answer: true of the merge that is there when `commit` is that one."""
    try:
        data = json.loads(_file(ctx).read_text(encoding="utf-8"))
        if data["format"] != 1:
            return None
        found = Kept(data["commit"], data["code"], data["words"])
    except (OSError, ValueError, KeyError, TypeError, RecursionError):
        return None
    return found if all(isinstance(v, str) for v in (found.commit, found.code, found.words)) else None


def _keep(ctx: Context, commit: str, code: str, words: str) -> None:
    data = {"format": 1, "commit": commit, "code": code, "words": words}
    try:
        write_atomic(_file(ctx), json.dumps(data, ensure_ascii=False) + "\n")
    except OSError as e:  # only the line `Merged with` of the result is lost
        journal.unexpected(e)


def _drop(ctx: Context) -> None:
    try:
        _file(ctx).unlink()
    except OSError:
        pass


# --- the merge -------------------------------------------------------------------------------------------


def _look(ctx: Context) -> Tuple[Optional[merged.Merge], Optional[str], Optional[str]]:
    """(the merge of this work in the target, the head of the target, why `origin` could not be asked), after a fetch."""
    fetched, entry = target.refresh(ctx), _entry(ctx)
    if fetched.error is not None or fetched.head is None or entry is None:
        return None, fetched.head, publish.git_reason(fetched.error or "không đọc được lượt rà đã duyệt")
    return merged.find(ctx.git, fetched.head, ctx.base, *entry, ctx.git.head("HEAD")), fetched.head, None


def _message(ctx: Context, title: str) -> str:
    """No forge acts on it: a merge into the main branch closes the issue that `Fix #12` names."""
    said = " ".join(title.split())
    return "Merge %s" % publish.branch(ctx) + (": " + parted(said) if said and not scan_secrets(said) else "")


def _with_git(ctx: Context, plan: Plan, head: str, title: str, code: str, words: str) -> Optional[str]:
    git = ctx.git
    if git.user() is None:
        return "git chưa có tên và email của bạn: đặt `git config user.name` và `git config user.email`"
    commit = git.commit_merge(head, [plan.head, head], _message(ctx, title))
    _keep(ctx, commit, code, words)  # before the push: its answer may never come
    why = git.push(commit, "refs/heads/" + plan.target)
    if why is None:
        return None
    done, _, unknown = _look(ctx)
    if done is not None and done.commit == commit:
        return None
    if unknown is None:
        _drop(ctx)
    return publish.git_reason(why)


def _with_command(ctx: Context, plan: Plan, title: str, code: str, words: str) -> Optional[str]:
    git, name = ctx.git, publish.branch(ctx)
    there, why = git.remote_head(name)
    if why is not None:
        return "không hỏi được `origin`: " + publish.git_reason(why)
    if there is None:
        return "nhánh `%s` chưa có trên `origin`; đẩy nó lên trước" % name
    if git.head(there) is None or git.change_version(there) != plan.version or not git.is_ancestor(plan.head, there):
        return "nhánh `%s` trên `origin` không phải bản đã rà: có phần CHƯA rà, hay thiếu phần đã rà" % name
    request = {
        "format": FORMAT,
        "url": plan.url or "",
        "head": name,
        "base": plan.target,
        "commit": there,
        "title": title,
    }
    said, why = publish.ask(ctx, plan.way, request, "lệnh merge")
    if said is None:
        return why
    if type(said.get("merged")) is not bool:
        return "lệnh merge trả về `merged` không phải true hay false"
    if not said["merged"]:
        reason = said.get("reason")
        return publish.told(reason) if isinstance(reason, str) and reason.strip() else "lệnh merge nói chưa merge được mà không nêu lý do"
    for wait in WAITS:
        time.sleep(wait)
        done, _, _ = _look(ctx)
        if done is not None:
            _keep(ctx, done.commit, code, words)
            return None
    return "lệnh merge nói đã merge, nhưng chưa thấy ở `%s` trên `origin`; gõ `/aw tiếp` để xem lại" % shown(plan.target)


def run(ctx: Context, plan: Plan, title: str, code: str, words: str) -> Optional[str]:
    """Merge what `plan` says; why it is not merged, None when it is. `code`, `words`: what the person typed.

    Everything is looked at again first: a merge that is there already is not done twice, and a target that moved, or a
    branch with something the report did not read, is not merged at all."""
    with journal.timed("merge", "git" if plan.way == MERGE_WITH_GIT else "command") as told:
        try:
            why = _run(ctx, plan, title, code, words)
        except GitError as e:
            why = publish.git_reason(str(e))
        told["outcome"] = "done" if why is None else "failed"
    return why


def _run(ctx: Context, plan: Plan, title: str, code: str, words: str) -> Optional[str]:
    git, name = ctx.git, shown(plan.target)
    done, now, why = _look(ctx)
    if why is not None:
        return "không hỏi được `origin`: " + why
    if done is not None:
        return None if done.mismatch is None else "`%s` đã có một lần merge của việc này, mà không đúng bản đã rà" % name
    if now != plan.head:
        return "`%s` vừa có commit mới, khác lúc bạn xem gói" % name
    head = git.head("HEAD")
    if head is None or git.change_version(head) != plan.version:
        return "nhánh việc có phần sửa chưa rà"
    if not git.is_ancestor(plan.head, head):
        return "nhánh việc chưa có phần mới của `%s`: agent gọi `aw sync` rồi rà lại" % name
    other = publish.elsewhere(ctx)
    if other is not None:
        return other
    if plan.way != MERGE_WITH_GIT:
        return _with_command(ctx, plan, title, code, words)
    stopped = publish.held(ctx, head)
    if stopped is not None:
        return stopped[1]
    return _with_git(ctx, plan, head, title, code, words)
