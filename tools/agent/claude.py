"""The name the declaration of this repo gives to `aw agent claude` (spec SP5b); the code is in the engine
(`src/aw/adapters/claude_agent.py`, D-225). A repo that uses `aw` names `python3 aw/aw.py agent claude …` instead."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from aw.adapters.claude_agent import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
