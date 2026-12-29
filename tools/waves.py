"""How much time the tasks of finished works would have saved by running side by side (spec SP22 §2).

    python tools/waves.py                    # the works of this repo
    python tools/waves.py --repo ../other    # of another repo that uses `aw`

Two tasks can only run side by side when no file can match the `Code` of both, and neither was planned after a review the
other came before. What the plan does not say, whether a task needs the result of an earlier one, cannot be seen here:
the figure is the most that could be saved, never what would be. Reads git only, changes nothing.
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from aw import stats, work  # noqa: E402
from aw.checks.breakdown import TASKS_FILE, _patterns  # noqa: E402
from aw.formats import spec_for  # noqa: E402
from aw.formats.read import parse  # noqa: E402
from aw.git import Git  # noqa: E402

IDLE = 3600  # seconds with no commit of the work: nobody was at it, the time is not of the task
_OPENED = re.compile(r"aw: mở (TSK-[0-9]+)")
_DONE = re.compile(r"aw: (TSK-[0-9]+) xong")
_TOKENS = re.compile(r"\*\*/|\*\*|\*|[^*]", re.DOTALL)


def overlap(one: str, other: str) -> bool:
    """Whether some path can match both patterns. `**/` counts as `**`, so it may say yes where the true answer is no,
    never the other way round."""
    a, b = (["**" if t == "**/" else t for t in _TOKENS.findall(p)] for p in (one, other))

    def takes(wild: str, token: str) -> bool:
        return wild == "**" or token != "/"

    @lru_cache(maxsize=None)
    def meet(i: int, j: int) -> bool:
        if i == len(a) and j == len(b):
            return True
        if i < len(a) and a[i].startswith("*") and (meet(i + 1, j) or (j < len(b) and takes(a[i], b[j]) and meet(i, j + 1))):
            return True
        if j < len(b) and b[j].startswith("*") and (meet(i, j + 1) or (i < len(a) and takes(b[j], a[i]) and meet(i + 1, j))):
            return True
        return i < len(a) and j < len(b) and a[i] == b[j] and meet(i + 1, j + 1)

    return meet(0, 0)


@dataclass
class Task:
    id: str
    code: List[str]
    seconds: float = 0.0
    round: int = 0  # how many reviews were there when it was first opened

    def meets(self, other: "Task") -> bool:
        return self.round != other.round or any(overlap(p, q) for p in self.code for q in other.code)


@dataclass
class Plan:
    name: str
    tasks: List[Task] = field(default_factory=list)
    whole: float = 0.0  # of the work, without the idle spans

    def waves(self) -> List[List[Task]]:
        """Each task as early as it can go, after every earlier one it meets."""
        level: Dict[str, int] = {}
        out: List[List[Task]] = []
        for n, task in enumerate(self.tasks):
            at = max((level[t.id] + 1 for t in self.tasks[:n] if task.meets(t)), default=0)
            level[task.id] = at
            out += [[] for _ in range(at + 1 - len(out))]
            out[at].append(task)
        return out

    @property
    def one_by_one(self) -> float:
        return sum(t.seconds for t in self.tasks)

    @property
    def side_by_side(self) -> float:
        """The longest chain of tasks that wait for each other."""
        ends: Dict[str, float] = {}
        for n, task in enumerate(self.tasks):
            ends[task.id] = task.seconds + max((ends[t.id] for t in self.tasks[:n] if task.meets(t)), default=0.0)
        return max(ends.values(), default=0.0)


def busy(times: Sequence[int]) -> float:
    return float(sum(b - a for a, b in zip(times, times[1:]) if b - a <= IDLE))


def read(git: Git, name: str) -> Optional[Plan]:
    commit = stats.ref(git, name)
    folder = "docs/aw/%s" % name
    raw, spec = (git.show(commit, "%s/%s" % (folder, TASKS_FILE)) if commit is not None else None), spec_for(TASKS_FILE)
    if commit is None or raw is None or spec is None:
        return None
    found = Plan(name, [Task(i.id, _patterns(i)) for i in parse(spec, raw.decode("utf-8", "replace"), TASKS_FILE)[0].items if i.id.startswith("TSK-")])
    by_id = {t.id: t for t in found.tasks}
    log: List[Tuple[str, int, str]] = []
    for line in git.run("log", "--reverse", "--format=%H %ct %s", commit, "--", folder).splitlines():
        sha, moment, subject = line.split(" ", 2)
        log.append((sha, int(moment), subject))
    found.whole = busy([at for _, at, _ in log])
    span: List[int] = []
    seen = set()
    for sha, at, subject in log:
        opened = _OPENED.match(subject)
        if opened is not None:
            span = [at]
            if opened.group(1) in by_id and opened.group(1) not in seen:
                seen.add(opened.group(1))
                by_id[opened.group(1)].round = sum(1 for p in git.ls(sha, folder) if p.startswith(folder + "/review/"))
        elif span:
            span.append(at)
            done = _DONE.match(subject)
            if done is not None:
                if done.group(1) in by_id:
                    by_id[done.group(1)].seconds += busy(span)
                span = []
    return found if found.tasks else None


def minutes(seconds: float) -> str:
    return "%d phút" % round(seconds / 60)


def text(plans: Sequence[Plan]) -> str:
    out = []
    for p in plans:
        saved = p.one_by_one - p.side_by_side
        out.append("%s: %d task, %d đợt" % (p.name, len(p.tasks), len(p.waves())))
        out += ["  đợt %d: %s" % (n, ", ".join("%s (%s)" % (t.id, minutes(t.seconds)) for t in wave)) for n, wave in enumerate(p.waves(), 1)]
        out.append(
            "  lần lượt %s, song song ít nhất %s; cả việc %s: bớt nhiều nhất %d%%"
            % (minutes(p.one_by_one), minutes(p.side_by_side), minutes(p.whole), round(100 * saved / p.whole) if p.whole else 0)
        )
    whole, saved = sum(p.whole for p in plans), sum(p.one_by_one - p.side_by_side for p in plans)
    if len(plans) > 1 and whole:
        out.append("mọi việc: bớt nhiều nhất %s trên %s (%d%%)" % (minutes(saved), minutes(whole), round(100 * saved / whole)))
    return "\n".join(out)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Các task của việc đã xong mà chạy song song thì bớt được nhiều nhất bao nhiêu.")
    parser.add_argument("--repo", type=Path, default=ROOT, help="repo có `docs/aw/` (mặc định: repo này)")
    args = parser.parse_args(argv)
    git = Git(args.repo.resolve())
    plans = [p for p in (read(git, s.name) for s in work.status(git)) if p is not None]
    print(text(plans) if plans else "không việc nào có kế hoạch task")
    return 0


if __name__ == "__main__":
    sys.exit(main())
