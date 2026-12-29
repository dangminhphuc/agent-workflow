"""How good and how steady the judge command is (spec SP16): works with one planted fault each, judged again and again.

    python tools/bench/judge.py                 # check the set, say how many times the judge would be asked
    python tools/bench/judge.py --run           # ask it (this spends the quota of the account behind the command)

Every case is the good work of `base/` with the edits of `cases.json` on it. The tool builds the package as the engine
does, runs the command on it, reads the answer with the engine's own reader, and counts. It never touches a real work.
"""

from __future__ import annotations

import argparse
import json
import shlex
import subprocess
import sys
import tempfile
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, FrozenSet, List, Optional, Sequence, Tuple

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "src"))

import aw  # noqa: E402
from aw import judge  # noqa: E402
from aw.checks import Context  # noqa: E402
from aw.checks import invariants  # noqa: E402
from aw.contract import load_contract  # noqa: E402
from aw.declaration import Loaded, parse_declaration, split_command  # noqa: E402
from aw.git import Git  # noqa: E402
from aw.pointers import split_list  # noqa: E402
from aw.state import State  # noqa: E402
from aw.store import WorkDir  # noqa: E402
from aw.text import digest  # noqa: E402

CASES = "aw-judge-cases/1"
RESULT = "aw-judge-bench/1"
NAME = "2026-01-05-khoa-tai-khoan"
_WORK = "work/"  # of `base/` and of a case: the files of the work, not of the repo
_CODE = ".txt"  # ending of the code files of `base/`, so that no tool of this repo takes them for its own


class SetError(Exception):
    """The set of cases is broken: nothing measured with it would mean anything."""


@dataclass(frozen=True)
class Case:
    name: str
    key: str  # of the pass: `require-stage`…
    edits: Tuple[Dict[str, str], ...]
    wanted: FrozenSet[str]  # capabilities that must fail, or what must be reported (paragraphs, requirements); none: a clean case
    why: str


@dataclass(frozen=True)
class Answer:
    """One run: what it marked as wrong, or the `problem` that makes it no verdict."""

    marked: FrozenSet[str]
    notes: Dict[str, str]
    problem: str
    seconds: float
    cost: Dict[str, float]


@dataclass
class Score:
    case: Case
    answers: List[Answer] = field(default_factory=list)

    @property
    def valid(self) -> List[Answer]:
        return [a for a in self.answers if not a.problem]

    @property
    def caught(self) -> int:
        return sum(1 for a in self.valid if self.case.wanted <= a.marked)

    @property
    def extra(self) -> int:
        """The runs that marked something the case does not plant."""
        return sum(1 for a in self.valid if a.marked - self.case.wanted)

    @property
    def steady(self) -> Optional[bool]:
        """Whether every run gave the same verdicts; None with fewer than two."""
        return None if len(self.valid) < 2 else len({a.marked for a in self.valid}) == 1


# --- the set ----------------------------------------------------------------------------------------


def base_files(folder: Path) -> Dict[str, str]:
    found = {}
    for path in sorted(p for p in folder.rglob("*") if p.is_file()):
        name = path.relative_to(folder).as_posix()
        found[name[: -len(_CODE)] if name.endswith(_CODE) else name] = path.read_text(encoding="utf-8")
    return found


def read_cases(path: Path) -> List[Case]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("format") != CASES:
        raise SetError("`%s` không theo khuôn %s" % (path.name, CASES))
    out: List[Case] = []
    keys = {p.key for stage in judge.PASSES.values() for p in stage}
    for raw in data["cases"]:
        expect = raw["expect"]
        if raw["pass"] not in keys or set(expect) not in ({"fail"}, {"findings"}):
            raise SetError("ca `%s`: `pass` hay `expect` sai" % raw.get("name"))
        wanted = frozenset(expect.get("fail", expect.get("findings")))
        if bool(wanted) != bool(raw["edits"]):
            raise SetError("ca `%s`: ca có lỗi cài phải có sửa đổi, ca sạch thì không" % raw["name"])
        out.append(Case(raw["name"], raw["pass"], tuple(raw["edits"]), wanted, raw["why"]))
    if len({c.name for c in out}) != len(out):
        raise SetError("hai ca trùng tên")
    return out


def edited(files: Dict[str, str], case: Case) -> Dict[str, str]:
    """`files` with the edits of `case`: `old` must stand exactly once, and a new file must be new. A change of the base
    that would silently empty a case is an error here."""
    out = dict(files)
    for edit in case.edits:
        name, old = edit["file"], edit.get("old")
        if old is None:
            if name in out:
                raise SetError("ca `%s`: `%s` đã có, phải nói rõ `old`" % (case.name, name))
            out[name] = edit["new"]
        elif out.get(name, "").count(old) != 1:
            raise SetError("ca `%s`: chữ cần thay ở `%s` không có đúng một chỗ" % (case.name, name))
        else:
            out[name] = out[name].replace(old, edit["new"])
    return out


def build(root: Path, files: Dict[str, str]) -> Context:
    """The case as a real repo at `root`: the code and the declaration committed as the base, the work on top."""

    def git(*args: str) -> str:
        who = ["-c", "user.name=bench", "-c", "user.email=bench@example.invalid", "-c", "commit.gpgsign=false"]
        done = subprocess.run(["git", *who, *args], cwd=str(root), stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)
        return done.stdout.decode("utf-8").strip()

    def write(name: str, text: str) -> None:
        path = root.joinpath(*name.split("/"))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))

    git("init", "-q", "-b", "main")
    engine = "%s sha256:%s" % (aw.__version__, "0" * 64)
    for name, text in files.items():
        if not name.startswith(_WORK):
            write(name, text.replace("@ENGINE@", engine))
    git("add", "-A")
    git("commit", "-q", "-m", "điểm xuất phát")
    base = git("rev-parse", "HEAD")
    work = WorkDir(Git(root), NAME)
    for name, text in files.items():
        if name.startswith(_WORK):
            write("%s/%s" % (work.rel, name[len(_WORK) :]), text.replace("@BASE@", base))
    git("add", "-A")
    git("commit", "-q", "-m", "artifact của việc")
    declaration, problems = parse_declaration(files["aw/repo.md"].replace("@ENGINE@", engine))
    if declaration is None:
        raise SetError("lời khai của ca không đọc được: %s" % "; ".join(str(p) for p in problems))
    return Context(load_contract(), Git(root), work, Loaded(declaration, [], True, base), State(work.path), [], base)


def pass_of(ctx: Context, case: Case) -> judge.Pass:
    stage = case.key.split("-")[0]
    return next(p for p in judge.passes(ctx, stage) if p.key == case.key)


def broken_files(ctx: Context) -> List[str]:
    """The files of the work the engine cannot read: a planted fault must be one that only a judge sees."""
    found = [(rel, ctx.parsed(rel).error) for rel in sorted(ctx.work.texts()) if rel.endswith(".md")]
    return ["%s: %s" % (rel, error) for rel, error in found if error is not None]


def prepare(root: Path, files: Dict[str, str], case: Case) -> Tuple[Context, judge.Pass, str]:
    ctx = build(root, edited(files, case))
    broken = broken_files(ctx)
    if broken:
        raise SetError("ca `%s` sai khuôn, máy đã chặn trước khi tới agent chấm: %s" % (case.name, "; ".join(broken)))
    p = pass_of(ctx, case)
    told = "src:" if p.name == judge.ISOLATED else "REQ-" if p.stage == judge.DOUBTING else None  # what its `findings` name
    stray = sorted(w for w in case.wanted if w not in p.capabilities and not (told and w.startswith(told)))
    if stray:
        raise SetError("ca `%s` chờ mã không thuộc bước chấm `%s`: %s" % (case.name, case.key, ", ".join(stray)))
    return ctx, p, judge.package(ctx, p)


# --- one run ----------------------------------------------------------------------------------------


def ask(ctx: Context, p: judge.Pass, text: str, argv: Sequence[str], timeout: float) -> Answer:
    start = time.monotonic()

    def no(problem: str, cost: Optional[Dict[str, float]] = None) -> Answer:
        return Answer(frozenset(), {}, problem, time.monotonic() - start, cost or {})

    try:
        done = subprocess.run(list(argv), cwd=str(ctx.git.root), input=text.encode("utf-8"), stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout)
    except subprocess.TimeoutExpired:
        return no("quá %g giây" % timeout)
    except OSError as e:
        return no("không chạy được: %s" % (e.strerror or type(e).__name__))
    _, cost = judge._usage(done.stderr.decode("utf-8", "replace"))
    if done.returncode != 0:
        return no("thoát với mã %d" % done.returncode, cost)
    found = judge.parse_result(done.stdout, p)
    if found is None:
        return no("trả lời sai hình", cost)
    if judge._no_fail(found) and invariants.unresolved_passes(ctx, found):
        return no("con trỏ không giải được", cost)  # the engine takes no such `pass` either (`judge._judged`)
    marked = {c["id"]: c["note"] for c in found["capabilities"] if c["verdict"] == "fail"}
    marked.update((name, f["note"]) for f in found["findings"] for name in split_list(f["pointer"]) if name)
    notes = {name: judge._said(note) for name, note in marked.items()}
    return Answer(frozenset(marked), notes, "", time.monotonic() - start, cost)


def measure(cases: Sequence[Case], files: Dict[str, str], commands: Dict[str, List[str]], runs: int, jobs: int, timeout: float, work: Path) -> List[Score]:
    scores = [Score(c) for c in cases]
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        waiting = []
        for number, score in enumerate(scores):
            ctx, p, text = prepare(_folder(work, number), files, score.case)
            argv = commands[p.name]
            waiting.append([pool.submit(ask, ctx, p, text, argv, timeout) for _ in range(runs)])
        for score, futures in zip(scores, waiting):
            score.answers = [f.result() for f in futures]
            print(line(score), flush=True)
    return scores


def _folder(work: Path, number: int) -> Path:
    path = work / ("%02d" % number)
    path.mkdir()
    return path


# --- how it is told ---------------------------------------------------------------------------------


def line(score: Score) -> str:
    good, total = score.valid, len(score.answers)
    if score.case.wanted:
        said = "bắt %d/%d" % (score.caught, len(good))
        said += ", kèm mục khác ở %d lượt" % score.extra if score.extra else ""
    else:
        said = "báo nhầm %d/%d" % (score.extra, len(good))
    if score.steady is False:
        said += ", các lượt không giống nhau"
    if len(good) < total:
        why = Counter(a.problem for a in score.answers if a.problem).most_common()
        said += "; %d lượt không tính (%s)" % (total - len(good), ", ".join("%s ×%d" % w for w in why))
    return "%-30s %-18s %s" % (score.case.name, score.case.key, said)


def rates(scores: Sequence[Score]) -> Dict[str, Tuple[int, int]]:
    """Name of a measure -> (how many, of how many). Runs without a verdict count in `unusable` alone."""
    planted, clean = [s for s in scores if s.case.wanted], [s for s in scores if not s.case.wanted]
    told = [s for s in scores if s.steady is not None]
    asked = sum(len(s.answers) for s in scores)
    return {
        "caught": (sum(s.caught for s in planted), sum(len(s.valid) for s in planted)),
        "false_alarms": (sum(s.extra for s in clean), sum(len(s.valid) for s in clean)),
        "steady": (sum(1 for s in told if s.steady), len(told)),
        "unusable": (asked - sum(len(s.valid) for s in scores), asked),
    }


_TOLD = {"caught": "lượt bắt được lỗi cài", "false_alarms": "lượt báo nhầm ở ca sạch", "steady": "ca mà mọi lượt phán giống nhau", "unusable": "lượt không tính được"}


def summary(scores: Sequence[Score]) -> List[str]:
    out = []
    for name, (some, of) in rates(scores).items():
        out.append("%-34s %d/%d%s" % (_TOLD[name], some, of, " (%d%%)" % round(100 * some / of) if of else ""))
    spent: Dict[str, float] = {}
    for score in scores:
        for a in score.answers:
            for key, value in a.cost.items():
                spent[key] = spent.get(key, 0) + value
    if spent:
        out.append("%-34s %s" % ("đã tốn (ước tính của lệnh chấm)", ", ".join("%s %g" % (k, round(v, 4)) for k, v in sorted(spent.items()))))
    return out


def as_json(scores: Sequence[Score], commands: Dict[str, List[str]], mark: str) -> Dict[str, Any]:
    return {
        "format": RESULT,
        "engine": aw.__version__,
        "set": mark,
        "commands": {name: digest(shlex.join(argv)) for name, argv in commands.items()},
        "rates": {k: list(v) for k, v in rates(scores).items()},
        "cases": [
            {
                "name": s.case.name, "pass": s.case.key, "wanted": sorted(s.case.wanted),
                "answers": [{"marked": sorted(a.marked), "notes": a.notes, "problem": a.problem, "seconds": round(a.seconds, 1), "cost": a.cost} for a in s.answers],
            }
            for s in scores
        ],
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Đo lệnh chấm trên bộ đề có lỗi cài sẵn.")
    parser.add_argument("--run", action="store_true", help="hỏi lệnh chấm thật (tốn quota của tài khoản đứng sau lệnh đó); không có thì chỉ kiểm bộ đề")
    parser.add_argument("--runs", type=int, default=3, help="số lượt mỗi ca (mặc định 3)")
    parser.add_argument("--jobs", type=int, default=2, help="số lượt chạy cùng lúc (mặc định 2)")
    parser.add_argument("--only", action="append", default=[], help="chỉ các ca có tên hay bước chấm này; dùng được nhiều lần")
    parser.add_argument("--judge", help="lệnh chấm (mặc định: `tools/agent/claude.py judge` của repo này)")
    parser.add_argument("--isolated", help="lệnh chấm cách ly (mặc định: `tools/agent/claude.py judge-isolated`)")
    parser.add_argument("--timeout", type=float, default=float(judge.TIMEOUT), help="giây cho một lượt")
    parser.add_argument("--out", type=Path, help="ghi kết quả ra file JSON này")
    args = parser.parse_args(argv)
    wrapper = [sys.executable, str(ROOT / "tools" / "agent" / "claude.py")]
    commands = {
        judge.STAGE: split_command(args.judge) if args.judge else [*wrapper, "judge"],
        judge.ISOLATED: split_command(args.isolated) if args.isolated else [*wrapper, "judge-isolated"],
    }
    if args.runs < 1 or args.jobs < 1:
        parser.error("`--runs` và `--jobs` phải từ 1")
    try:
        files, cases = base_files(HERE / "base"), read_cases(HERE / "cases.json")
        mark = digest(json.dumps([files, (HERE / "cases.json").read_text(encoding="utf-8")], sort_keys=True))
        chosen = [c for c in cases if not args.only or c.name in args.only or c.key in args.only]
        if not chosen:
            raise SetError("không ca nào khớp `--only`")
        with tempfile.TemporaryDirectory(prefix="aw-bench-") as folder:
            if not args.run:
                for number, case in enumerate(chosen):
                    prepare(_folder(Path(folder), number), files, case)
                planted = sum(1 for c in chosen if c.wanted)
                print("Bộ đề dùng được: %d ca (%d có lỗi cài, %d sạch)." % (len(chosen), planted, len(chosen) - planted))
                print("Chạy thật sẽ hỏi lệnh chấm %d lượt: thêm `--run`. Mỗi lượt tốn quota của tài khoản đứng sau lệnh." % (len(chosen) * args.runs))
                return 0
            scores = measure(chosen, files, commands, args.runs, args.jobs, args.timeout, Path(folder))
    except SetError as e:
        print("bộ đề hỏng: %s" % e, file=sys.stderr)
        return 1
    print()
    print("\n".join(summary(scores)))
    if args.out is not None:
        args.out.write_text(json.dumps(as_json(scores, commands, mark), ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
        print("đã ghi %s" % args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
