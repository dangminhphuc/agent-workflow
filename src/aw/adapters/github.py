"""`aw forge github`, `aw forge github-merge`: the commands of `## Pull request` for a repo on GitHub (spec SP25 §5.3,
SP10 §5.6).

`aw-pr/1` on stdin, the link on stdout: finds the open pull request of the branch or makes one. `aw-merge/1` on stdin,
whether it is merged on stdout. What went wrong is the last line of stderr. All of it goes through the `gh` the person is
signed in with: no token is read or kept here.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from aw.declaration import find_program
from aw.git import Git
from aw.merging import FORMAT as MERGE_FORMAT
from aw.publish import FORMAT
from aw.text import parted

COMMAND = "python3 aw/aw.py forge github"
MERGE_COMMAND = "python3 aw/aw.py forge github-merge"
METHODS = ("merge", "squash", "rebase")  # of a merge on GitHub; a repo may allow only some
TIMEOUT = 20.0  # seconds for one call; there are three at most, and the engine waits 60
BEGIN, END = "<!-- aw:begin -->", "<!-- aw:end -->"
_HOST = "github.com"
_FIELDS = ("base", "head", "title", "body")
_MERGE_FIELDS = ("url", "base", "head", "commit")
_NAME = r"[A-Za-z0-9._-]+"
_ORIGIN = re.compile(
    r"(?:(?:https?|ssh)://(?:[^/]*@)?(?P<host>%s)(?::[0-9]+)?/|(?:[^/@:]+@)?(?P<alias>%s):/?)(?P<repo>%s/%s?)(?:\.git)?/*" % (_NAME, _NAME, _NAME, _NAME)
)


class _Failed(Exception):
    """Why there is no answer; one line for the person."""


_REFUSED = re.compile(r"(?:gh: )?(.*) \(HTTP (?:405|409|422)\)")  # GitHub read the request and will not merge


# --- the words -------------------------------------------------------------------------------------------

_ENTITY = re.compile(r"&(?=#|commat;|num;)")  # `&#64;` and `&commat;` are read as `@`
_FENCE = re.compile(r" *(`{3,}|~{3,})(.*)")
_SPAN = re.compile(r"(?<!`)(`+)(?!`)(.*?)(?<!`)\1(?!`)")
_MARK = "<!-- -->"


def _split(text: str) -> str:
    """Words that are no code, with nothing in them that GitHub acts on."""
    return parted(_ENTITY.sub("&amp;", text.replace("<!--", "&lt;!--")), _MARK)


def quiet_title(text: str) -> str:
    """The same for a title: a squash merge makes it the message of the commit, and `Fix #12` there closes issue 12."""
    return parted(text)


def _code(text: str) -> str:
    """Code stays as it is; only the marks of the part the engine rewrites may not stand in it."""
    return text.replace(BEGIN, BEGIN.replace("<", "&lt;", 1)).replace(END, END.replace("<", "&lt;", 1))


def _paragraph(lines: List[str]) -> List[str]:
    """Lines with no blank one between them. Code in backticks is left alone where each line pairs its own: where a
    span may go over a line, a list item, a cell of a table or a link in `<…>`, GitHub's reading and this one could
    differ, and then nothing is code."""
    if any("\\`" in line or re.search("[`<]", _SPAN.sub("", line)) or any("|" in m.group() for m in _SPAN.finditer(line)) for line in lines):
        return [_split(line) for line in lines]
    out = []
    for line in lines:
        said, at = "", 0
        for span in _SPAN.finditer(line):
            said += _split(line[at : span.start()]) + _code(span.group())
            at = span.end()
        out.append(said + _split(line[at:]))
    return out


def quiet(text: str) -> str:
    """`text` as the words of a pull request that call nobody, refer to no issue and close none.

    Code is left as it is. Any doubt of what is code is settled for words: a stray `<!-- -->` seen in code costs less
    than a stranger called by it.
    """
    out: List[str] = []
    waiting: List[str] = []  # the lines of the paragraph being read
    fence = ""  # its marks, while in one
    sure = True

    def flush() -> None:
        out.extend(_paragraph(waiting) if sure else [_split(line) for line in waiting])
        waiting.clear()

    for line in text.split("\n"):
        if fence:
            end = line.strip()
            if not line.startswith("    ") and end.startswith(fence) and not end.strip(fence[0]):
                fence = ""
            out.append(_code(line))
            continue
        found = _FENCE.fullmatch(line) if sure else None
        if found and not (found.group(1)[0] == "`" and "`" in found.group(2)):
            flush()
            if line[0] != " ":
                fence = found.group(1)
                out.append(_code(line))
                continue
            sure = False  # it may stand in a list item, and end with it, or at an indent counted from it
        if re.match(r" *<[A-Za-z/!?]", line) and not re.match(r" *<https?:", line):  # HTML: backticks mean nothing in it
            sure = False
        waiting.append(line)
        if not line.strip():
            flush()
    flush()
    return "\n".join(out)


def rewritten(old: str, new: str) -> Optional[str]:
    """`old` with what stands between the two marks replaced; None when a mark is gone: the person wrote it anew."""
    start = old.find(BEGIN)
    end = old.find(END, start + len(BEGIN)) if start >= 0 else -1
    if end < 0:
        return None
    return old[: start + len(BEGIN)] + "\n" + new.strip("\n") + "\n" + old[end:]


# --- the calls -------------------------------------------------------------------------------------------


def _where(url: Optional[str]) -> Optional[Tuple[str, str]]:
    """(host, `owner/repo`) of a remote; None for one that is not on a forge."""
    found = _ORIGIN.fullmatch((url or "").strip())
    if found is None:
        return None
    host = (found.group("host") or found.group("alias")).lower()
    return (_HOST if host == "ssh." + _HOST else host), found.group("repo")


def declared(git: Git) -> Optional[str]:
    """The command for `Open` where this machine can use it: `origin` on github.com, and `gh`."""
    where = _where(git.push_url())
    return COMMAND if where is not None and where[0] == _HOST and find_program(git.root, "gh") else None


def _gh(root: Path, host: str, args: List[str], given: Optional[Dict[str, str]] = None) -> Any:
    """What `gh api` answered, read as JSON."""
    program = find_program(root, "gh")
    if program is None:
        raise _Failed("không thấy chương trình `gh` (GitHub CLI) trong PATH")
    try:
        ran = subprocess.run(
            [program, "api", "--hostname", host, *args],
            input=b"" if given is None else json.dumps(given).encode("ascii"),
            capture_output=True,
            timeout=TIMEOUT,
            env=dict(os.environ, GH_PROMPT_DISABLED="1"),
        )
    except subprocess.TimeoutExpired:
        raise _Failed("`gh` không trả lời sau %g giây" % TIMEOUT) from None
    except OSError as e:
        raise _Failed("không chạy được `gh`: %s" % (e.strerror or type(e).__name__)) from None
    if ran.returncode == 4:  # what `gh` exits with when nobody is signed in
        raise _Failed("`gh` chưa đăng nhập ở %s: chạy `gh auth login`" % host)
    if ran.returncode != 0:
        said = [line.strip() for line in ran.stderr.decode("utf-8", "replace").splitlines() if line.strip()]
        raise _Failed("; ".join(said) or "`gh` thoát với mã %d" % ran.returncode)
    try:
        return json.loads(ran.stdout.decode("utf-8"))
    except (ValueError, RecursionError):
        raise _Failed("không đọc được câu trả lời của `gh`") from None


def _is_of(pull: Any, request: Dict[str, str]) -> bool:
    """Whether `pull` is the one of this branch: GitHub lists every pull request when it takes no notice of a filter."""
    try:
        return bool(pull["head"]["ref"] == request["head"] and pull["base"]["ref"] == request["base"])
    except (KeyError, TypeError):
        return False


def _link(pull: Any) -> str:
    url = pull.get("html_url") if isinstance(pull, dict) else None
    if not isinstance(url, str):
        raise _Failed("câu trả lời của `gh` không có link của pull request")
    return url


def _here(git: Git) -> Tuple[str, str]:
    where = _where(git.push_url())
    if where is None:
        raise _Failed("`origin` không phải địa chỉ của một repo trên GitHub")
    return where


def _listed(git: Git, request: Dict[str, str]) -> List[Any]:
    """The open pull requests from `head` into `base`."""
    host, repo = _here(git)
    fields = ["state=open", "head=%s:%s" % (repo.split("/")[0], request["head"]), "base=" + request["base"]]
    listed = _gh(git.root, host, ["--method", "GET", "repos/%s/pulls" % repo, *(part for field in fields for part in ("-f", field))])
    if not isinstance(listed, list):
        raise _Failed("không đọc được câu trả lời của `gh`")
    return [pull for pull in listed if _is_of(pull, request)]


def _open(git: Git, request: Dict[str, str]) -> str:
    """The link of the open pull request of the branch, made when there is none."""
    host, repo = _here(git)
    pulls = "repos/%s/pulls" % repo
    words = quiet(request["body"]).strip("\n")
    for pull in _listed(git, request):
        old = pull.get("body")
        new = rewritten(old, words) if isinstance(old, str) else None
        if new is not None and new != old:
            try:
                _gh(git.root, host, ["--method", "PATCH", "%s/%d" % (pulls, int(pull["number"])), "--input", "-"], {"body": new})
            except (_Failed, KeyError, TypeError, ValueError):
                pass  # the words are older than the change; the pull request is still the one to merge
        return _link(pull)
    sent = {"title": quiet_title(request["title"]), "head": request["head"], "base": request["base"], "body": "%s\n%s\n%s\n" % (BEGIN, words, END)}
    return _link(_gh(git.root, host, ["--method", "POST", pulls, "--input", "-"], sent))


def _merge(git: Git, request: Dict[str, str], method: str) -> Optional[str]:
    """Merge the pull request of the branch at `commit`, which GitHub refuses when its head is another; None when it is
    merged, else why GitHub does not merge it.

    It is looked at first: on the web a pull request can be turned to another branch, and it would be merged there."""
    host, repo = _here(git)
    found = re.fullmatch(r"https?://([^/]+)/([^/]+/[^/]+)/pull/([1-9][0-9]*)/?", request["url"])
    if found is not None and (found.group(1).lower(), found.group(2).lower()) == (host, repo.lower()):
        pull = _gh(git.root, host, ["--method", "GET", "repos/%s/pulls/%s" % (repo, found.group(3))])
        if not _is_of(pull, request):
            return "pull request không còn là của nhánh `%s` vào `%s`" % (request["head"], request["base"])
    else:
        pull = next(iter(_listed(git, request)), None)
        if pull is None:
            return "không có pull request nào đang mở từ `%s` vào `%s`" % (request["head"], request["base"])
    if pull.get("merged") is True:
        return None
    if pull.get("state") == "closed":
        return "pull request đã đóng mà chưa merge"
    try:
        path = "repos/%s/pulls/%d" % (repo, int(pull["number"]))
    except (KeyError, TypeError, ValueError):
        raise _Failed("không đọc được câu trả lời của `gh`") from None
    try:
        said = _gh(git.root, host, ["--method", "PUT", path + "/merge", "--input", "-"], {"sha": request["commit"], "merge_method": method})
    except _Failed as e:  # it may be merged all the same: an answer gets lost, somebody was faster
        try:
            again = _gh(git.root, host, ["--method", "GET", path])
        except _Failed:
            again = None
        if isinstance(again, dict) and again.get("merged") is True:
            return None
        refused = _REFUSED.fullmatch(str(e))
        if refused is None:
            raise
        return "GitHub: " + refused.group(1)
    if not isinstance(said, dict) or said.get("merged") is not True:
        raise _Failed("không đọc được câu trả lời của `gh`")
    return None


def main(action: str = "github", method: str = METHODS[0]) -> int:
    form, fields = (FORMAT, _FIELDS) if action == "github" else (MERGE_FORMAT, _MERGE_FIELDS)
    try:
        request = json.loads(sys.stdin.buffer.read().decode("utf-8"))
    except (AttributeError, ValueError, RecursionError):  # a stdin that is not a file, not UTF-8, or no JSON
        request = None
    right = isinstance(request, dict) and request.get("format") == form and all(isinstance(request.get(k), str) for k in fields)
    if not right:
        print("cần một object `%s` ở stdin; engine gọi lệnh này, không ai phải gõ" % form, file=sys.stderr)
        return 1
    answer: Dict[str, Any] = {"format": form}
    try:
        if action == "github":
            answer["url"] = _open(Git(Path.cwd()), request)
        else:
            why = _merge(Git(Path.cwd()), request, method)
            answer["merged"] = why is None
            if why is not None:
                answer["reason"] = why
    except _Failed as e:
        print(e, file=sys.stderr)
        return 1
    print(json.dumps(answer))
    return 0
