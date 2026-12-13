# SP4b2 — `implement`: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `aw.pyz` đi tiếp từ `breakdown` xong → mọi task xong, test và quét đạt → `next` nói `verify` chưa làm, thuộc `SP4c`, trên Linux (CI chỉ Ubuntu với 3.x; Windows và macOS đã bỏ khỏi CI: D-139, D-144).

**Architecture:** Chạy lệnh dự án gom về một chỗ (`aw.runner`, đọc JUnit ở `aw.junit`), cây điểm xuất phát dựng tạm ở `aw.basetree`. Bằng chứng (`aw.evidence`) gắn phiên bản thay đổi (`Git.change_version`). Task (`aw.tasks`), quét (`aw.scan`), ngoại lệ (`aw.exceptions`), phụ thuộc Python (`aw.pydeps`) là các module nhỏ riêng; checker của stage ở `aw.checks.implement`. `aw.loop` thêm một cổng cho `implement` trước bước kiểm chung, như cổng của việc `high` ở `design`.

**Tech Stack:** Python ≥ 3.9, chỉ thư viện chuẩn (không `tomllib`); `git`; pytest, mypy `--strict`.

**Spec:** `docs/specs/SP4b2-implement.md` (D-104). Quyết định: D-097, D-103. Dữ liệu: `docs/specs/SP3a-data.md` §5.4–5.7. Vòng chạy: `docs/specs/SP3b-run.md` §5.8–5.11. Repo đích: `docs/specs/SP3c-repo.md` §5.2–5.4. Luật: `interface/stages/04-implement.md`, `interface/invariants.md`, `interface/job-types.md`. Khung: `docs/plans/SP4a-core.md`, `docs/plans/SP4b1-design-breakdown.md`.

## Global Constraints

- Như Global Constraints của plan SP4b1 (Python 3.9, chỉ thư viện chuẩn, `mypy --strict`, UTF-8 LF, `/`, tiếng Việt, mã thoát 0/1/2, terminal thật cho lệnh của người, mọi lần ghi qua `aw.store`, checker không ném lỗi).
- Lệnh dự án: không qua shell; chạy ở gốc cây đang xét; `stdin` là `DEVNULL`; tìm chương trình bằng `declaration.find_program`; đầu ra chỉ giữ phần trích cuối tối đa 4000 ký tự **sau khi** đã bỏ dòng có secret (`scan_secrets`) và che dữ liệu cá nhân theo lời khai.
- Không bao giờ ghi hay in giá trị secret: phát hiện secret chỉ là file, dòng, loại, băm dòng (`aw.text.digest`).
- Lời khai, mẫu tắt tại chỗ, `Production code`, `Fence files` đọc ở điểm xuất phát (`ctx.declaration`, `INV-014`).
- Phiên bản thay đổi = `Git.change_version(commit)`; mọi bằng chứng ghi `commit` và `change_version`.
- Worktree tạm luôn bị xoá (cả khi lỗi): `try/finally`, `git worktree remove --force`, rồi `git worktree prune`.
- Thời gian tối đa một lệnh dự án: `RUN_TIMEOUT = 1800` giây (chỗ spec §6 để người làm quyết); quá thì lượt đó hỏng.
- Chạy test: `.venv/bin/pytest`, `.venv/bin/mypy`. Mỗi task xong: cả hai sạch, commit kèm dòng ghi công của phiên, sửa `PROGRESS.md` mục Bước tiếp theo, push `v2`.

## Review Focus

1. Lệnh test treo hay in ra một mật khẩu — lượt hỏng có lý do, `test.json` không chứa mật khẩu (Task 2).
2. Đường dẫn có dấu cách, chữ có dấu, file bị xoá hay đổi tên trong thay đổi — đối chiếu `Code`, `Outside plan`, quét đều đúng file (Task 1, 5).
3. Agent sửa file trong `docs/aw/` bằng tay rồi `task done` — từ chối, không commit gì (Task 5).
4. Repo không có commit xuất phát (`Base: none`) — không chạy gì trên điểm xuất phát, mọi phát hiện là mới, `INV-009/010` không có test cũ (Task 3, 4, 7).
5. Worktree tạm còn sót sau một lần `aw` bị giết giữa chừng — lần sau dọn được, không báo nhánh lạ (Task 3).

## Chỗ plan tự đặt thêm (người xem khi duyệt plan)

1. `RUN_TIMEOUT` 1800 giây cho mọi lệnh dự án; chưa cho lời khai đổi.
2. Worktree tạm đặt ở thư mục tạm của hệ điều hành (`tempfile.mkdtemp(prefix="aw-base-")`), không trong repo.
3. Lượt cuối (test, quét, luật, tái hiện) do `next` chạy khi mọi task xong và chưa có lượt cho phiên bản hiện tại; agent không có lệnh riêng để gọi nó.
4. Mã mục chặn (`secret:<file>#L<n>:<loại>`…) dùng số dòng trên thay đổi; dấu ngoại lệ không phủ số dòng mà phủ băm dòng, nên chèn dòng phía trên không làm mất dấu nhưng làm đổi mã mục — máy tìm dấu theo `(file, loại, băm dòng)`.
5. `pyproject.toml` đọc bằng bộ đọc tối giản (chỉ `[project] dependencies` và `[project.optional-dependencies]`, mảng chuỗi một hay nhiều dòng); chỗ không đọc được là phát hiện của `CAP-implement-09`, không phải bỏ qua.

## File Structure

```
src/aw/formats/change.py    CHANGE (khuôn change.md)
src/aw/junit.py             đọc báo cáo JUnit
src/aw/runner.py            khớp dòng lệnh, chạy lệnh dự án, ghi commands.json; `aw run`
src/aw/basetree.py          worktree tạm ở một commit, chép thêm file
src/aw/evidence.py          lượt test (test.json), khoá dùng lại, lượt cuối
src/aw/tasks.py             trạng thái task, task start/done/record, task.json
src/aw/scan.py              phát hiện secret và luật repo, tắt tại chỗ, so hai cây, nhóm; security.json
src/aw/exceptions.py        EXC-n: đề nghị, dấu, còn hiệu lực
src/aw/pydeps.py            phụ thuộc trực tiếp Python
src/aw/checks/implement.py  CAP-implement-*, INV-006, 008, 009, 010, 012, 018
sửa: git.py, declaration.py, formats/__init__.py, formats/declaration.py, pointers.py, store.py,
     checks/registry.py, loop.py, commands.py, packages.py, cli.py
tests/engine/: test_junit.py, test_runner.py, test_basetree.py, test_evidence.py, test_tasks.py,
     test_scan.py, test_exceptions.py, test_pydeps.py, test_checks_implement.py, test_loop_implement.py;
     mở rộng test_git.py, test_formats.py, test_declaration.py, test_registry.py, test_cli.py,
     checks_data.py, flow_data.py, test_e2e.py
```

---

### Task 1: Phiên bản thay đổi, khuôn `change.md`, lời khai đọc được quét, nhãn lát

**Files:** Create `src/aw/formats/change.py`; Modify `git.py`, `declaration.py`, `formats/__init__.py`, `checks/registry.py`, `cli.py`; Test `test_git.py`, `test_formats.py`, `test_declaration.py`, `test_registry.py`, `test_cli.py`, `checks_data.py`.

**Interfaces — Produces:**
- `Git.change_version(commit: str) -> str`: `"sha256:" + hex` của các dòng `ls-tree -r -z --full-tree` (`<mode> <kind> <oid>\t<path>`, sắp theo path) bỏ mọi path dưới `docs/aw/`.
- `Git.changed(base: Optional[str], commit: str) -> List[Tuple[str, str]]`: `(trạng thái A|M|D, path)` từ `diff --name-status -z --no-renames`, bỏ `docs/aw/`; `base` None → mọi file ở `commit` là `A`.
- `Git.added_lines(base: Optional[str], commit: str, path: str) -> List[Tuple[int, str]]`: dòng thêm (số dòng trên `commit`, chữ) từ `diff -U0`; `base` None → mọi dòng.
- `CHANGE = FileSpec(kind="change", title="Change", sections=(TableSpec("Outside plan", ("File", "Task", "Reason")), TableSpec("Modified tests", ("Test", "Action", "Reason")), TableSpec("Suppressions", ("Location", "Reason")), TableSpec("New dependencies", ("Name", "Version", "Decision or reason")), TableSpec("Library versions", ("Name", "Old", "New")), TableSpec("Knowledge", ("Item", "Document")), TableSpec("Tests", ("Requirement", "Test"))))`. `ARTIFACT_FILES["change.md"] = CHANGE`. `Action`: `modified`, `deleted`, `renamed <tên mới>`.
- `Declaration.disabled_groups() -> Dict[str, str]` (nhóm → lý do), `Declaration.added_groups() -> List[Tuple[str, str, str]]` (tên, lệnh, báo cáo), `Declaration.reputation() -> bool`, `Declaration.rules() -> List[Tuple[str, str, str]]` (tên, điều phải đúng, lệnh). `default` → rỗng / `True`.
- `registry`: `INV-011` → `Pending("SP4c")`; `cli.LATER_COMMANDS["import"] = "SP4c"`.
- `checks_data.CHANGE`: bản đạt rỗng (mọi bảng không dòng), `checks_data.CHANGE_ROWS(**rows)` dựng bản có dòng.

- [ ] **Step 1: Test** — `test_change_version_ignores_docs_aw` (commit chỉ đổi `docs/aw/x.md` → cùng phiên bản; đổi `src/a.py` → khác); `test_changed_lists_add_modify_delete_with_spaces` (file `src/b c.py`, `src/ủa.py`); `test_added_lines_numbers_on_new_side`; `test_change_format_round_trips`; `test_declaration_scans_and_rules_accessors` (bản có `### Disabled groups` `sast` kèm lý do → `{"sast": "<lý do>"}`; `default` → `{}`, `reputation() is True`); `test_registry_inv_011_is_sp4c`; `test_cli_import_is_sp4c`.
- [ ] **Step 2:** `.venv/bin/pytest tests/engine -k "change_version or changed_lists or added_lines or change_format or scans_and_rules or inv_011 or import_is"` → FAIL.
- [ ] **Step 3:** Hiện thực theo Interfaces.
- [ ] **Step 4:** `.venv/bin/pytest tests && .venv/bin/mypy` → đạt.
- [ ] **Step 5:** Commit `feat(aw): phiên bản thay đổi, khuôn change.md (SP4b2 Task 1)`, push.

### Task 2: Chạy lệnh dự án, JUnit, `aw run`

**Files:** Create `src/aw/junit.py`, `src/aw/runner.py`; Modify `cli.py`; Test `test_junit.py`, `test_runner.py`, `test_cli.py`.

**Interfaces — Produces:**
- `junit.read(path: Path) -> Dict[str, str]`: `<classname>::<name>` → `passed|failure|error|skipped`; gốc `testsuite`/`testsuites`; trùng tên giữ trạng thái xấu nhất (`error` > `failure` > `skipped` > `passed`). `junit.JunitError(Exception)` khi không đọc được.
- `runner.match(commands: Sequence[Command], argv: Sequence[str]) -> Optional[Command]`: trùng `split_command(argv_text)`, hoặc dòng kết thúc ` *` và `argv` bắt đầu bằng phần trước ` *`.
- `@dataclass(frozen=True) runner.Ran`: `argv: List[str]`, `kind: str`, `exit_code: Optional[int]`, `tests: Optional[Dict[str, str]]`, `problem: Optional[str]`, `output: str`, `at: str`. `ok` = `problem is None and exit_code == 0 and (tests is None or không test nào failure/error)`.
- `runner.execute(root: Path, command: Command, argv: Sequence[str], masking: Tuple[bool, List[str]], timeout: float = RUN_TIMEOUT) -> Ran`: xoá file khớp `Report` không được git theo dõi (`declaration.is_tracked`) trước khi chạy; chạy; `Kind: test` thì đọc báo cáo mới ghi (không có → `problem`).
- `runner.log(work: WorkDir, stage: str, ran: Ran) -> None`: nối vào `evidence/commands.json` (`{"format": 1, "work": …, "runs": [{stage, argv, exit_code, at}]}`) qua `store.save_json`.
- `aw run -- <lệnh…>`: việc đang ở `implement` (`loop.current_stage`), khớp một dòng `implement` của `ctx.declaration`, chạy ở gốc worktree việc, ghi log, in phần trích, thoát 0 khi `ok`. Stage khác hay không khớp: thoát 1 “lệnh ngoài danh sách của stage”.

- [ ] **Step 1: Test** — `test_junit_worst_status_wins`, `test_junit_rejects_non_junit`; `test_match_exact_and_star` (`make test *` khớp `make test -k a`, không khớp `make tests`); `test_execute_no_report_is_a_problem`; `test_execute_output_drops_secret_lines` (lệnh in `password = "hunter2hunter2"` → `"hunter2hunter2" not in ran.output`); `test_execute_timeout` (timeout 1 giây, lệnh ngủ 5 → `problem` nêu quá giờ); `test_execute_does_not_delete_tracked_report`; `test_cli_run_refuses_outside_list`, `test_cli_run_logs_command`.
- [ ] **Step 2:** chạy các test trên → FAIL.
- [ ] **Step 3:** Hiện thực. `declaration._try` giữ nguyên hành vi (không bắt buộc chuyển sang `runner`).
- [ ] **Step 4:** `.venv/bin/pytest tests && .venv/bin/mypy` → đạt.
- [ ] **Step 5:** Commit `feat(aw): chạy lệnh dự án, aw run (SP4b2 Task 2)`, push.

### Task 3: Cây điểm xuất phát tạm

**Files:** Create `src/aw/basetree.py`; Test `test_basetree.py`.

**Interfaces — Produces:**
- `basetree.checkout(git: Git, commit: str, extra: Mapping[str, bytes] = {}) -> ContextManager[Path]`: `git worktree add --detach <mkdtemp(prefix="aw-base-")> <commit>`, ghi `extra` (đường dẫn `/` → nội dung, từ chối `..` và đường tuyệt đối), trả thư mục; ra khỏi `with` thì xoá worktree và thư mục, kể cả khi lỗi.
- `basetree.sweep(git: Git) -> None`: xoá worktree `aw-base-*` sót (thư mục không còn hay không khoá) rồi `worktree prune`; gọi ở đầu mỗi `checkout`.

- [ ] **Step 1: Test** — `test_checkout_has_base_files_and_extra`; `test_checkout_removed_on_error` (ném trong `with` → `git worktree list` không còn); `test_sweep_cleans_leftover` (dựng worktree `aw-base-x`, xoá thư mục, `sweep` → hết); `test_extra_refuses_parent_path`.
- [ ] **Step 2:** → FAIL. **Step 3:** Hiện thực. **Step 4:** `pytest`, `mypy` → đạt.
- [ ] **Step 5:** Commit `feat(aw): cây điểm xuất phát tạm (SP4b2 Task 3)`, push.

### Task 4: Lượt test, `test.json`, `CAP-implement-02`

**Files:** Create `src/aw/evidence.py`; Create `src/aw/checks/implement.py`; Modify `checks/registry.py`; Test `test_evidence.py`, `test_checks_implement.py`.

**Interfaces — Consumes:** `runner.execute`, `basetree.checkout`, `Git.change_version`. **Produces:**
- `evidence.base_key(ctx: Context) -> str`: digest của `ctx.base` (hay `none`), digest lời khai đang đọc (`ctx.declaration`), `aw.__version__`.
- `evidence.run_tests(ctx: Context, root: Path) -> Dict[str, Any]`: một lượt: `{"commands": [Ran dạng dict], "tests": {tên: trạng thái}, "broken": bool}` (`broken` khi lệnh nào có `problem`).
- `evidence.ensure_base(ctx: Context) -> Optional[str]`: chưa có lượt điểm xuất phát với `base_key` hiện tại thì chạy (trong `basetree.checkout`; `ctx.base` None → ghi `"base": "none"`), lưu `test.json`; trả lý do hỏng hay None.
- `evidence.final(ctx: Context) -> bool`: lượt cuối của phiên bản hiện tại đã có chưa (`test.json["change"]["change_version"]`).
- `evidence.run_final_tests(ctx: Context) -> None`: lượt trên `HEAD` của worktree việc, ghi `"change": {commit, change_version, …}`.
- `evidence.load(ctx: Context, name: str) -> Optional[Dict[str, Any]]` cho `test`, `task`, `security`, `reproduction`.
- `implement.implement_02(ctx) -> List[Finding]`: không có lượt cuối hiện hành → finding; lệnh hỏng → finding; test `passed` ở điểm xuất phát mà trên thay đổi `failure`/`error`/vắng và không có dòng `Modified tests` cho nó (hay cho file của nó, Task 9) → finding nêu tên test.
- Registry: `"CAP-implement-02": Check(("implement",), pre=implement.implement_02)`.

- [ ] **Step 1: Test** — `test_base_run_reused_when_key_same` (gọi `ensure_base` hai lần → lệnh chạy một lần); `test_base_run_redone_when_declaration_changes`; `test_base_none_runs_nothing`; `test_02_old_failure_may_stay`; `test_02_new_failure_blocks`; `test_02_stale_final_blocks` (commit mã sau lượt cuối → finding).
- [ ] **Step 2:** → FAIL. **Step 3:** Hiện thực. **Step 4:** `pytest`, `mypy` → đạt.
- [ ] **Step 5:** Commit `feat(aw): lượt test và test.json (SP4b2 Task 4)`, push.

### Task 5: Task: `start`, `done`, `record`; `CAP-implement-01`, `03`

**Files:** Create `src/aw/tasks.py`; Modify `checks/implement.py`, `checks/registry.py`, `commands.py`, `cli.py`, `store.py` (nếu cần cho `state.tasks`); Test `test_tasks.py`, `test_checks_implement.py`, `test_cli.py`.

**Interfaces — Consumes:** `runner`, `Git.changed`, `Git.commit`, `formats.change.CHANGE`. **Produces:**
- `state.other["tasks"]`: `{"TSK-n": {"status": "todo|open|done|waiting", "commit": str|None, "change_version": str|None, "last": "ok|proof|undeclared|unknown-proof"|None}}`; trạng thái mặc định `todo`.
- `tasks.order(ctx) -> List[str]` (thứ tự `task-plan.md`); `tasks.status(ctx, tid) -> str`; `tasks.open_task(ctx) -> Optional[str]`.
- `tasks.start(work: WorkDir, tid: Optional[str]) -> str`: không `tid` → task `todo` đầu tiên (còn task mở → từ chối); `tid` là task `done` → mở lại (chỉ khi mọi task trước nó đã `done`).
- `tasks.code_of(ctx, tid) -> List[str]`; `tasks.outside(ctx, tid: Optional[str], paths: Sequence[str]) -> List[str]`: path không khớp `Code` (dùng `declaration.pattern_regex`) và không có dòng `Outside plan` với `Task` = `tid` (hay `none`).
- `tasks.done(work: WorkDir) -> str`: theo spec §5.3 (bốn bước): file dưới `docs/aw/` trong `git.dirty()` → từ chối, không commit; thiếu khai → ghi `last: "undeclared"`, thoát 1 nêu file; commit `aw: <TSK-n> — <tiêu đề>`; `Proof: manual` → `waiting`; `Proof` không khớp dòng `implement` → `last: "unknown-proof"`; chạy `runner.execute` trên worktree việc, ghi `task.json[TSK-n] = {commit, change_version, proof: Ran}`, `done` hay `last: "proof"`.
- `tasks.record(console: Console, work: WorkDir, tid: str) -> str`: người, terminal; hỏi ba đoạn nhiều dòng (“Kiểm gì”, “Thấy gì”, “Vì sao không viết test được”), từ chối đoạn rỗng; ghi `task.json[tid]["manual"] = {by, checked, saw, why_no_test, at, change_version}` và `done`.
- `tasks.reset(state: State, changed: Iterable[str]) -> None`: đưa các task đó về `todo`.
- `implement.implement_01(ctx)`: thứ tự đúng (không task `done` nào đứng sau một task chưa `done` lúc nó xong — dựa vào `commit` theo thứ tự trong lịch sử), mọi task `done`, mỗi task có `proof.ok` hay `manual` đủ ba ý.
- `implement.implement_03(ctx)`: mọi file đổi từ điểm xuất phát tới `HEAD` được phủ: đi qua từng commit mã của việc (`aw: TSK-n — …`), file của commit đó khớp `Code` của task đó hay có dòng `Outside plan`; file đổi trong commit không task (`aw: ngoài task`) phải có dòng `Task` = `none`.
- CLI: `aw task start [TSK-n]`, `aw task done`, `aw task record TSK-n`; gỡ `task` khỏi `LATER_COMMANDS`.

- [ ] **Step 1: Test** — `test_start_takes_first_todo`; `test_start_refuses_while_open`; `test_start_reopens_done_task`; `test_done_commits_and_runs_proof`; `test_done_refuses_docs_aw_edit` (không commit nào mới); `test_done_outside_code_needs_row` (rồi thêm dòng → đạt); `test_done_manual_waits`; `test_record_refuses_empty_part`; `test_record_needs_terminal`; `test_done_unknown_proof`; `test_01_all_done`; `test_03_outside_row_covers_file`; `test_03_file_with_space_in_name`.
- [ ] **Step 2:** → FAIL. **Step 3:** Hiện thực. **Step 4:** `pytest`, `mypy` → đạt.
- [ ] **Step 5:** Commit `feat(aw): task start/done/record (SP4b2 Task 5)`, push.

### Task 6: Vòng chạy `implement`

**Files:** Modify `loop.py`, `checks/registry.py`, `packages.py`, `redo.py`, `commands.py`; Test `test_loop_implement.py`, `test_packages.py`, `test_registry.py`.

**Interfaces — Consumes:** `evidence.ensure_base`, `evidence.final`, `evidence.run_final_tests`, `tasks.*`. **Produces:**
- `registry.IMPLEMENTED` thêm `"implement"`; mọi mã `implement` còn `Pending("SP4b2")` vẫn chặn tới task của nó.
- `loop._implement_gate(run: _Run, ctx: Context) -> Optional[Step]`: bảng spec §5.3 từ dòng đầu tới dòng “mọi task xong, chưa có lượt cuối” (chạy `evidence.run_final_tests` và các lượt cuối của Task 7, 10 khi `run.act`; `peek` không chạy gì, trả bước `work` “chờ lượt cuối: agent gọi `aw next`”). Gọi trong `_stage` sau `work_reasons`, trước `registry.run`, chỉ khi `stage == "implement"`.
- `work_reasons` ở `implement` chỉ xét output `change` (khung `change.md` sinh như artifact khác); `test-evidence`, `task-evidence`, `security-evidence` do cổng ghi, không bao giờ là bước `work`. Thứ tự trong `_stage` ở `implement`: cổng trước, rồi `work_reasons`.
- `INV-005` thêm `implement` vào `stages` (`built_from` của `change`); `inv.inv_017` ở `implement` không coi mã đổi là vi phạm quyền ghi (đã do `CAP-implement-03` giữ) và đối chiếu `commands.json` của stage với dòng `implement` của lời khai.
- Bộ đếm lỗi: khoá `task:<TSK-n>` (dùng `_count` có sẵn); `stuck` như SP4a.
- Mã đổi lúc không task nào mở (`git.dirty()` ngoài `docs/aw/`, `.aw/`) và không có dòng `Outside plan` → bước `fix` nêu file; có dòng thì bước `work` bảo `aw task done` (commit `aw: ngoài task`, không chạy `Proof`). Thêm nhánh này vào `tasks.done` khi không task mở.
- Kế hoạch được duyệt lại: `redo` tính `TSK` đổi (đã có ở SP4b1) → `tasks.reset` lúc `next` thấy `built_from` của `implement` cũ; xoá lượt cuối.
- `packages.work` ở `implement`: task mở (`task_view`), `Code`, `Proof`, dòng lệnh `implement` được chạy qua `aw run`, file đang sửa dở ngoài `Code`; `packages.human` nêu `aw task record TSK-n`, `aw confirm EXC-n`, `aw confirm dep:<tên>`.
- Hết task và qua mọi kiểm → `NotImplementedStage("verify", "SP4c")` như cũ (không đổi `_step`).

- [ ] **Step 1: Test** — `test_next_runs_base_once`; `test_next_points_to_first_task`; `test_next_fix_after_failed_proof`; `test_stuck_after_three_failed_proofs`; `test_next_human_for_manual_task`; `test_next_fix_for_code_outside_any_task`; `test_peek_runs_nothing`; `test_replanned_task_back_to_todo`; `test_all_done_then_verify_is_sp4c` (dùng checker giả cho mã còn `Pending`).
- [ ] **Step 2:** → FAIL. **Step 3:** Hiện thực. **Step 4:** `pytest`, `mypy` → đạt.
- [ ] **Step 5:** Commit `feat(aw): vòng chạy implement (SP4b2 Task 6)`, push.

### Task 7: Quét secret, luật repo, tắt tại chỗ, nhóm; `CAP-implement-05`, `06`, `07`, `08`

**Files:** Create `src/aw/scan.py`; Modify `checks/implement.py`, `checks/registry.py`, `evidence.py`; Test `test_scan.py`, `test_checks_implement.py`.

**Interfaces — Consumes:** `secrets.scan_secrets`, `runner.execute`, `basetree.checkout`, `Declaration.rules/disabled_groups/added_groups/reputation/inline_suppressions`. **Produces:**
- `@dataclass(frozen=True) scan.Hit`: `group: str` (`secret` hay `rule:<tên>`), `file: str`, `line: int`, `kind: str` (loại secret hay thông điệp luật), `line_hash: str`, `suppressed_by: Optional[str]` (mẫu khớp).
- `scan.secrets_in(root: Path, files: Sequence[str]) -> List[Hit]`: file văn bản UTF-8 (bỏ file nhị phân, không UTF-8) được git theo dõi, bỏ `docs/aw/`.
- `scan.rule_hits(root: Path, name: str, command: str, timeout: float) -> Tuple[List[Hit], Optional[str]]`: dòng `<file>:<dòng>: <thông điệp>`; mã thoát ∉ {0, 1} → lý do hỏng.
- `scan.suppressed(lines: Sequence[str], line: int, patterns: Sequence[str]) -> Optional[str]`: mẫu khớp cùng dòng hay dòng ngay trên.
- `scan.groups(ctx: Context, files: Sequence[str]) -> Dict[str, str]`: `secret` → `run`; `sast`, `sca` → `disabled` hay `pending`; `iac`, `container` → `not-applicable` nếu không file nào khớp `Dockerfile*`, `*.tf`, `docker-compose*.y*ml`, `*.bicep`, hay YAML có cả `apiVersion:` và `kind:` ở đầu dòng; nhóm khai thêm → `pending`; kiểm danh tiếng: `pending` khi `reputation()`, `disabled` khi tắt.
- `scan.compare(base: Optional[List[Hit]], change: List[Hit], touched: Set[str], base_lines: Callable[[str, int], Optional[str]]) -> List[Dict[str, Any]]`: mỗi phát hiện trên thay đổi với `new`, `blocking`, `suppressed`, `item` (mã mục spec §5.6). Luật chặn theo spec §5.5: secret mới luôn chặn, tắt chỉ gỡ cho secret có sẵn khi dòng giống hệt điểm xuất phát và chỗ tắt có ở đó; secret có sẵn trong file thuộc `touched` chặn; luật mới không bị tắt chặn.
- `evidence.run_final_security(ctx: Context) -> None`: quét hai cây (điểm xuất phát dùng lại theo `base_key`), ghi `security.json` (`groups`, `scanner: aw.__version__`, `findings`, `rules`, `exceptions` giữ nguyên mục cũ). Gọi từ cổng của Task 6 cạnh lượt test cuối.
- `implement.implement_05/06(ctx)`: mục chặn chưa có ngoại lệ hiệu lực (Task 8 cung cấp `exceptions.in_force`; task này dùng hàm giả trả rỗng), nhóm `pending`/hỏng → finding “chưa làm, thuộc SP4d” hay lý do.
- `implement.implement_07(ctx)`: mỗi dòng thêm (`Git.added_lines`) khớp mẫu tắt có dòng `Suppressions` với `Location` = `code:<file>#L<n>` và lý do không rỗng.
- `implement.implement_08(ctx)`: `reputation()` → finding “chưa làm, thuộc SP4d”; tắt → không finding.

- [ ] **Step 1: Test** — `test_new_secret_blocks_even_suppressed`; `test_old_secret_untouched_file_not_blocking`; `test_old_secret_in_touched_file_blocks`; `test_old_suppressed_secret_line_edited_blocks`; `test_secret_value_never_in_json` (đọc `security.json` thô); `test_rule_new_violation_blocks_old_recorded`; `test_rule_bad_exit_is_broken`; `test_suppression_same_or_previous_line`; `test_groups_iac_by_file_name`; `test_groups_sast_disabled_by_declaration`; `test_07_new_suppression_needs_row`; `test_08_reputation_pending_unless_off`; `test_base_none_all_new`.
- [ ] **Step 2:** → FAIL. **Step 3:** Hiện thực. **Step 4:** `pytest`, `mypy` → đạt.
- [ ] **Step 5:** Commit `feat(aw): quét secret, luật repo, tắt tại chỗ (SP4b2 Task 7)`, push.

### Task 8: Ngoại lệ; `CAP-implement-13`, `14`

**Files:** Create `src/aw/exceptions.py`; Modify `commands.py`, `cli.py`, `pointers.py`, `checks/implement.py`, `checks/registry.py`, `packages.py`; Test `test_exceptions.py`, `test_checks_implement.py`, `test_cli.py`, `test_pointers.py`.

**Interfaces — Produces:**
- `exceptions.add(work: WorkDir, item: str, reason: str) -> str`: `item` phải đang chặn trong `security.json` mới nhất; lý do không rỗng, qua `scan_secrets`; cấp `EXC-n` (bộ đếm `state.ids["EXC"]`), nối vào `security.json["exceptions"]` `{id, item, key, reason}` với `key = (file, kind, line_hash)` hay `group:<nhóm>`.
- `exceptions.digest(work_name: str, key: str, reason: str) -> str`.
- `exceptions.in_force(ctx: Context, finding: Dict[str, Any]) -> Optional[str]`: `EXC-n` có dấu `confirm` (`target: "EXC-n"`) khớp `digest` với nội dung hiện tại; dòng đổi → None.
- `aw exception add <mục> <lý do…>` (agent); `aw confirm EXC-n` / `aw reject EXC-n <lý do>` (người): in mục, lý do, đoạn mã ±2 dòng (dòng secret thay bằng `(dòng có secret, không in)`), hỏi `yes`.
- `pointers`: `EXC-n` giải được khi có trong `security.json`; bỏ `EXC` khỏi `_LATER`.
- `implement.implement_14(ctx)`: mỗi ngoại lệ được tính có lý do không rỗng và dấu khớp; `HUMAN["CAP-implement-13"]`: post: `EXC` chờ người → bước `human`.

- [ ] **Step 1: Test** — `test_add_only_blocking_item`; `test_confirm_then_line_change_loses_mark`; `test_exception_not_for_group_of_items` (một `EXC` không gỡ mục thứ hai cùng nhóm); `test_confirm_never_prints_secret`; `test_reject_returns_fix_step`; `test_pointer_exc_resolves`.
- [ ] **Step 2:** → FAIL. **Step 3:** Hiện thực. **Step 4:** `pytest`, `mypy` → đạt.
- [ ] **Step 5:** Commit `feat(aw): ngoại lệ EXC-n (SP4b2 Task 8)`, push.

### Task 9: Lời khai của thay đổi; `CAP-implement-04`, `09`–`12`, `INV-006`, `009`, `010`, `012`

**Files:** Create `src/aw/pydeps.py`; Modify `checks/implement.py`, `checks/registry.py`, `commands.py`, `cli.py`, `packages.py`; Test `test_pydeps.py`, `test_checks_implement.py`.

**Interfaces — Produces:**
- `pydeps.direct(read: Callable[[str], Optional[str]], files: Sequence[str]) -> Tuple[Dict[str, str], List[str]]`: tên chuẩn hoá (PEP 503: thường, `-_.` → `-`) → phần phiên bản; nguồn: `pyproject.toml` (`[project] dependencies`, `[project.optional-dependencies]`), `requirements*.txt` (bỏ chú thích, `-r`, `-e`, dòng trống); danh sách thứ hai là chỗ không đọc được.
- `implement.implement_04(ctx)`: test ở báo cáo điểm xuất phát vắng trên thay đổi → cần dòng `deleted` hay `renamed <tên mới>` (tên mới có trên thay đổi); file ở điểm xuất phát chứa tên (`<name>`) của một test ở báo cáo điểm xuất phát mà thay đổi sửa → cần dòng `Test` = file hay `file::tên`.
- `implement.implement_09(ctx)`: mỗi tên mới (có trên thay đổi, không ở điểm xuất phát) có dòng `New dependencies`; `Decision or reason` là `DEC-n` có `Chosen` mà `### Option <Chosen>` có `Dependencies` nêu tên đó, hoặc lý do không rỗng; chỗ không đọc được → finding.
- `implement.implement_11(ctx)` và `HUMAN["CAP-implement-10"]`: tên không trỏ `DEC` cần dấu `confirm` `target: "dep:<tên>"` phủ `(tên, phiên bản, lý do)`; thiếu → bước `human`. Lệnh `aw confirm dep:<tên>` / `aw reject dep:<tên> <lý do>`.
- `implement.implement_12(ctx)`: `REQ`/`DEC` có `Durable: yes` có dòng `Knowledge` với `doc:<file>` mà `Git.changed` có file đó (A|M) và file đúng khuôn tri thức (`knowledge.read`).
- `implement.inv_006(ctx)`: mỗi `REQ` có dòng `Tests` trỏ `test:<file>::<tên>` mà báo cáo lượt cuối có một test `passed` tên kết thúc bằng `::<tên>` và file có chuỗi đó; hoặc task `manual` có `Serves` gồm `REQ` đó và bản ghi.
- `implement.inv_009(ctx)` (refactor, perf): mỗi `REQ` loại giữ hành vi có dòng `Tests` mà tên có trong báo cáo điểm xuất phát.
- `implement.inv_010(ctx)` (refactor, perf): test điểm xuất phát vắng trên thay đổi chỉ được nếu dòng `renamed`.
- `implement.inv_012(ctx)` (chore): không file đổi khớp `Production code`; mỗi tên có phiên bản đổi có dòng `Library versions` đúng cũ, mới.

- [ ] **Step 1: Test** — `test_pydeps_pyproject_multiline_array`, `test_pydeps_requirements_skips_options`, `test_pydeps_unreadable_reported`; `test_04_deleted_test_needs_row`; `test_04_edited_test_file_needs_row`; `test_09_dec_names_dependency`; `test_09_no_dec_needs_reason_and_person`; `test_11_version_change_loses_mark`; `test_12_durable_needs_doc_in_change`; `test_inv_006_test_must_be_in_report`; `test_inv_006_manual_task_counts`; `test_inv_009_needs_base_test`; `test_inv_010_rename_allowed_delete_not`; `test_inv_012_chore_touching_src`.
- [ ] **Step 2:** → FAIL. **Step 3:** Hiện thực. **Step 4:** `pytest`, `mypy` → đạt.
- [ ] **Step 5:** Commit `feat(aw): kiểm lời khai của thay đổi (SP4b2 Task 9)`, push.

### Task 10: Test tái hiện (`INV-008`), phần bị đụng (`INV-018`)

**Files:** Modify `evidence.py`, `checks/implement.py`, `checks/registry.py`, `commands.py`, `cli.py`, `declaration.py`; Test `test_evidence.py`, `test_checks_implement.py`, `test_cli.py`, `test_declaration.py`.

**Interfaces — Produces:**
- `evidence.repro(work: WorkDir, pointer: str) -> str` (`aw repro test:<file>::<tên>`): việc `bugfix`; file phải là `A` trong `Git.changed`; chạy dòng `test` trong `basetree.checkout(git, base, {file: nội dung ở HEAD})`; ghi `reproduction.json` `{test, base: {status, commit}, change: None}`; trạng thái khác `failure` → thoát 1 nêu trạng thái.
- Lượt cuối (cổng Task 6) điền `reproduction.json["change"] = {status, change_version}` từ báo cáo lượt cuối.
- `implement.inv_008(ctx)`: `base.status == "failure"` và `change.status == "passed"` ở phiên bản hiện tại.
- `implement.inv_018_warn(ctx)`: phần lời khai (`declaration.part_digests` bản ở `HEAD` so bản ở điểm xuất phát) và file khớp `Fence files` mà thay đổi đụng, chưa có dấu riêng khớp → cảnh báo (không chặn ở `implement`).
- `aw approve touched` (người): in từng phần bị đụng (chữ đầy đủ), hỏi `yes` từng phần; ghi dấu `confirm` `target: "declaration:<phần>"` hay `"fence:<path>"` vào `approvals.json` của việc. Không ai bị đụng → “không có phần nào bị đụng”.

- [ ] **Step 1: Test** — `test_repro_red_on_base`; `test_repro_error_not_accepted` (file import mô-đun chưa có ở điểm xuất phát → `error`, thoát 1); `test_repro_file_must_be_new`; `test_inv_008_needs_green_on_change`; `test_inv_018_warns_on_declaration_edit`; `test_approve_touched_one_mark_per_part`.
- [ ] **Step 2:** → FAIL. **Step 3:** Hiện thực. **Step 4:** `pytest`, `mypy` → đạt.
- [ ] **Step 5:** Commit `feat(aw): tái hiện lỗi, phần bị đụng (SP4b2 Task 10)`, push.

### Task 11: Kịch bản đầu cuối, đối chiếu, đóng lát

**Files:** Modify `tests/engine/test_e2e.py`, `tests/engine/flow_data.py`, `tests/engine/test_registry.py`, `PROGRESS.md`, file plan này.

- [ ] **Step 1:** `World` của repo mẫu thêm `tests/run.py`: chạy `unittest` của `tests/`, ghi JUnit vào đường dẫn tham số (thư viện chuẩn, không cần `pytest`); lời khai mẫu có `| implement | test | \`python tests/run.py .aw/junit.xml *\` | \`.aw/junit.xml\` |` và tắt `sast`, `sca`, kiểm danh tiếng kèm lý do. Thêm `to_breakdown_done()`, `assert_verify_is_next()` (stderr chứa `verify`, `SP4c`).
- [ ] **Step 2:** Mỗi kịch bản spec §5.11 một test `test_e2e_<tên>`: `two_tasks_straight_line`, `proof_fails_three_times_stuck`, `file_outside_code_declared`, `manual_task_recorded`, `old_failing_test_may_stay`, `new_secret_blocks_then_fixed`, `old_secret_exception_then_line_changed`, `repo_rule_new_violation`, `dependency_with_and_without_decision`, `bugfix_repro_red_then_green`, `bugfix_repro_error_refused`, `refactor_deletes_test`, `chore_touches_production`, `reopen_task_after_last`, `reopen_breakdown_resets_task`, `sast_not_disabled_blocks`.
- [ ] **Step 3:** `python tools/build.py --out dist/aw.pyz && AW_PYZ=dist/aw.pyz .venv/bin/pytest tests/engine/test_e2e.py` → mọi test đạt. Build hai lần, `sha256sum` bằng nhau.
- [ ] **Step 4:** Đối chiếu: `test_no_pending_in_implemented_stages` thêm `implement`; mã còn `Pending` ở `implement` chỉ là `INV-011` (`SP4c`); `CAP-implement-08` và nhóm 4d là checker trả “chưa làm, thuộc SP4d” (không phải `Pending`).
- [ ] **Step 5:** Commit `feat(aw): kịch bản đầu cuối SP4b2 (Task 11)`, push, `gh run watch`; đỏ thì sửa trong task này.
- [ ] **Step 6 (người):** Repo thật (D-103.13): trong worktree của việc đã dừng ở `breakdown` (lần thử SP4b1), lệnh test đã có sẵn trong lời khai duyệt trước `aw start` (`docs/trial/SP4b1-repo.md`; thêm sau thì không được đọc, `INV-014`); agent làm theo gói tới khi `next` nói `verify` thuộc SP4c. Agent chuẩn bị lệnh, **không** gõ lệnh của người, không tự đánh dấu đạt. Ghi kết quả vào mục dưới.
- [ ] **Step 7:** Chỗ spec sai khi hiện thực ghi vào `docs/decisions.md` và sửa spec; `PROGRESS.md`: SP4b2 xong, bước tiếp theo SP4c. Commit, push.

## Kết quả thử repo thật

**Chưa chạy.** Chờ lần thử của SP4b1 (D-103.1) và Task 11.

### Lần thử 2026-12-13 (repo 1 `aw-trail`, D-148; duyệt do agent gõ theo D-149/D-150)
2 task (hàm `_stderr_cause`; nối vào `_try`), mỗi task proof junit-7 ~8 phút, đều đạt. Máy chặn đúng 3 đợt: (1) file test ngoài `Code` của task → khai `Outside plan`; (2) CAP-implement-04 coi cả file test có sẵn là "bị sửa" khi chỉ nối thêm test (~200 test phải khai) — phải chuyển sang file test mới + khai ngoài kế hoạch; thông báo liệt kê từng test không gợi ý rằng `covers()` nhận tên file; (3) CAP-implement-03 theo từng task commit. Secret scan chặn phát hiện mới kind `aws` do chuỗi mẫu trong test — phải ghép chuỗi ở runtime (quét hoạt động đúng). INV-008 đòi test tái hiện lỗi trong **file mới** và chứng minh nó `failure` ở điểm xuất phát (chạy full suite ~40 phút). INV-006 đòi con trỏ `test:<đường-dẫn-thật>::<tên>` — viết nhầm dạng id JUnit (dotted) làm stuck 3 lần, phải `aw continue` (lệnh người). Lượt máy chạy phụ thuộc PATH của phiên gọi `aw next` (thiếu venv thì hỏng — đúng bug việc này sửa).
