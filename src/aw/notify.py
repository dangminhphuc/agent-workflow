"""Tell the person away from the screen that a work waits on them (spec SP24 §2): the command they put in `AW_NOTIFY`.

Called at the end of a turn only, so nothing the agent runs reaches it. The message names the work and the stage and
never the code of the package: the code is for who has read what it approves.
"""

from __future__ import annotations

import json
import os
import subprocess
from typing import Optional

from aw import journal
from aw.declaration import split_command
from aw.pending import RULE, Package, place
from aw.state import write_atomic
from aw.store import WorkDir
from aw.text import digest

VARIABLE = "AW_NOTIFY"
LIMIT = 10.0  # seconds: the turn ends only after it
_TOLD = ".aw/person/%s.told"
_BROKEN = "aw · không báo ra ngoài được: lệnh ở `%s` %s"


def message(package: Package) -> str:
    what = "chờ bạn duyệt" if package.items else "cần lời của bạn" if package.asks else "cần bạn làm một việc"
    if [i.id for i in package.items] == [RULE]:
        return "aw · %s: chờ bạn duyệt một luật mới" % package.work
    return "aw · %s: %s ở %s" % (package.work, what, place(package.stage))


def _key(package: Package) -> str:
    return digest(json.dumps([package.stage, package.code, [i.id for i in package.asks], package.note], ensure_ascii=False))


def tell(work: WorkDir, package: Package) -> Optional[str]:
    """Run the command once for each package, the message as its last argument. What to say when it cannot run: never
    the command itself, which may hold a key."""
    wanted = os.environ.get(VARIABLE, "").strip()
    if not wanted:
        return None
    path, key = work.git.root / (_TOLD % work.name), _key(package)
    try:
        if path.is_file() and path.read_text(encoding="utf-8").strip() == key:
            return None
        write_atomic(path, key + "\n")  # before the run: a command that fails is told of once, not at every turn
        argv = split_command(wanted) + [message(package)]
        quiet = subprocess.DEVNULL
        done = subprocess.run(argv, stdin=quiet, stdout=quiet, stderr=quiet, timeout=LIMIT, cwd=str(work.git.root))
    except subprocess.TimeoutExpired:
        return _BROKEN % (VARIABLE, "chạy quá %d giây" % LIMIT)
    except (OSError, ValueError) as e:
        journal.crash(e)
        return _BROKEN % (VARIABLE, "không chạy được")
    return None if done.returncode == 0 else _BROKEN % (VARIABLE, "thoát với mã %d" % done.returncode)
