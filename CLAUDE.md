# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Start here

`PROGRESS.md` is the single entry point for resuming work: read its **Bước tiếp theo** (next step) and the sub-project table. Decisions live in `docs/decisions.md` (append-only: to change one, add a new `D-NNN` entry saying `Thay thế: D-NNN`, never edit the old one). Each sub-project (SP1…SP9) has a spec in `docs/specs/` and a plan in `docs/plans/`; code comments cite them (e.g. "spec SP4b2 §5.5"). Docs, CLI messages and findings are written in Vietnamese; code, identifiers and docstrings in English.

This is the v2 rewrite of the engine, on `main` (named `v2` until 2026-12-31, D-266). v1 is on `archived`: no shared history, never merge the two. Don't try to stay compatible with v1.

## Commands

Python ≥ 3.9 (mypy is pinned to `python_version = "3.9"`, so don't use newer syntax). A venv is at `.venv/`.

```
pip install -r requirements-dev.txt -e .
pytest --ignore=tests/engine/test_e2e.py     # unit suite (what CI runs first)
pytest tests/engine/test_loop.py::test_name  # single test
mypy                                         # strict; covers src, tests and tools
python -m aw_compiler check --root interface # check interface/ and that interface/generated is current
python -m aw_compiler generate --root interface   # rewrite interface/generated/overview.md
python tools/build.py --out dist/aw.pyz      # build the engine
AW_PYZ=dist/aw.pyz pytest -n auto tests/engine/test_e2e.py   # end-to-end scenarios run against the built .pyz
python -m aw --version                       # run the CLI from source
```

Never change the version in a PR: a PR merged into `main` is released by `.github/workflows/release.yml` (spec SP27), where a bot commits the next `YYYY.MM.N` (`tools/bump.py`) on top of the merge, tags it and makes the GitHub Release. So `git pull` after a merge. The bot leaves the engine pinned in `aw/repo.md` alone; on this repo run `aw` from the pinned `aw.pyz`, not from source: the versions differ and the engine refuses the declaration.

CI (`.github/workflows/ci.yml`; on `main` called by `release.yml`, on the tree with the new version) runs all of the above on Ubuntu × latest Python 3.x (3.9 removed per D-146, macOS removed per D-144; Windows removed from the matrix per D-139/D-140; add it back when SP4d4 ships the wrapper), and also requires that two builds of the `.pyz` have the same sha256 and that `python -I -S dist/aw.pyz --version` works. Keep code portable to Windows (paths, line ends, quoting).

## Architecture

Two packages in `src/`, both packed into the `.pyz`:

- **`aw_compiler`** — compiles the human-written SDLC interface (`interface/`: `overview.md`, `invariants.md`, `job-types.md`, `stages/00-plan … 07-operate`) into a machine contract. Deterministic, reports errors by line, and checks that `interface/generated/` matches. The human files are the source; the contract is a build product (D-013: it is not committed).
- **`aw`** — the runtime engine and CLI (`aw.cli` → `aw.commands`, `aw.work`, `aw.loop`, …). `aw.contract` loads the contract (from `aw/contract.json` inside the `.pyz`, or compiled from `interface/` in a checkout).

How the engine works (needs several files to see):

- **Stateless loop** (`loop.py`): nothing is remembered as "the current stage". Each `aw next` recomputes the step from saved files, approval records and `state.json`. Within a stage the order is fixed: declaration approved → outputs built from inputs → machine `pre` checks → judges → what waits on a person → machine `post` checks.
- **Work = a branch + worktree**: `aw start` creates branch `aw/<name>` and worktree `<repo>.aw/<name>` in the *target* repo. Artifacts for each stage are Markdown files whose formats are in `aw/formats/*` (parsed/validated per stage).
- **One save path** (`store.py`): format check → keep human fields → secret scan → atomic write → update `state.json` → commit exactly those files → delete drafts. A failed step leaves everything as it was, so it can be re-run.
- **Checkers** (`aw/checks/`): `registry.py` must hold exactly one entry per `machine` capability and per invariant of the contract (a checker, or "not done yet, slice X" which blocks the stage). Checkers run as `pre`/`post`, read only saved files (never drafts), and never raise on agent-written input — bad input becomes a finding.
- **Human vs agent commands**: commands marked "(chỉ người)" (`approve`, `confirm`, `answer`, `set`…) require an interactive terminal and a typed `yes` (`console.py`, `approvals.py`). Records bind to a content digest, so a changed artifact invalidates the approval. Fields only a person writes are marked †.
- **Secrets (INV-015)**: nothing the engine keeps or prints may contain a secret-looking line (`secrets.py`, `pointers.py`); findings carry a digest of the line, never the value.
- **Repo declaration** (`aw/repo.md`, `declaration.py`, `formats/declaration.py`): the target repo declares its commands (test, scan groups sast/sca/iac/container, deps command…). The engine knows no scanner or language: it runs the declared command (`runner.py`, no shell) and reads SARIF (`sarif.py`, `groupscan.py`) or `aw-deps/1` JSON (`deps.py`); `pydeps.py` is the built-in reader for Python projects.
- **Agent-agnostic core**: the contract between stages is only files, so any step can run from a blank session (D-004). Adapters for specific agents are SP5 (Claude Code: `aw adapter claude` hooks and `/aw-*` commands, SP5a; `tools/agent/claude.py` is the declared `Judge`/`Review` command, SP5b).

## Tests

`tests/compiler/` tests the compiler (including `test_real_interface.py` against the real `interface/`). `tests/engine/` tests the engine; `conftest.py` makes every test run with no access to the user's git config, and provides throwaway git repos and a scripted console. `*_data.py` files hold shared fixture content. `tests/engine/e2e_driver.py` must stay standalone (imports `aw` only from the `.pyz`).

The `.pyz` build is reproducible (sorted entries, fixed time and mode, LF line ends): keep it that way when touching `tools/build.py` or adding packaged files.

## Working agreements (from `PROGRESS.md`)

Stop only at a boundary (a decision written to `docs/decisions.md`, or a committed task); before stopping update **Bước tiếp theo**; commit after each decision/approval/task and push `main`. Brainstorm problems as a numbered list with a recommendation for each, and let the user pick.
