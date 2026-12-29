# SP11 — Log chẩn đoán ở repo đích: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Mỗi lần engine chạy để lại dòng log ở máy đó; `aw log export` gom thành một file; `tools/log_report.py` ở repo engine đọc file đó và chỉ ra chỗ tốn giờ, chỗ kẹt, chỗ nổ.

**Architecture:** Một module lá `aw.journal` giữ một ngăn xếp các lần đo đang mở (`timed`); nơi nào biết thêm thì `attach` vào lần đo trên cùng; đóng thì ghi một dòng. CLI mở lần đo ngoài cùng; hook, lệnh chấm, lệnh dự án mở lần đo con.
Bộ đọc là một script riêng, không import engine, để đọc được log của phiên bản khác.

**Tech Stack:** Python ≥ 3.9, chỉ thư viện chuẩn, pytest, mypy `--strict`.

**Spec:** `docs/specs/SP11-log-chan-doan.md` (D-226).

## Global Constraints

- Python ≥ 3.9, `mypy --strict` phủ `src`, `tests`, `tools`; chạy được trên Windows; `.pyz` dựng lặp lại được.
- Chữ in ra và thông báo bằng tiếng Việt; mã, tên, docstring bằng tiếng Anh. Tên riêng của Claude Code chỉ ở `aw/adapters/`.
- Log không bao giờ đổi mã thoát, đầu ra hay cây git của một lệnh; mọi lỗi của log bị nuốt trong `journal`.
- Không ghi chữ người gõ, mã nguồn, đầu ra lệnh dự án, `argv`. Chữ tự do chỉ ở `text`, `said`, đã qua `scan_secrets` và `mask_pii` (INV-015).
- Khuôn `aw-log/1`; `LIMIT = 4 << 20` byte một file; `TEXT_LIMIT = 2000` ký tự; `AW_LOG=0` tắt; quyền file `0600`.
- File log không được git của repo engine theo dõi: `.gitignore` có `.aw/` và `aw-log-*.jsonl`.
- Hook không chậm thêm quá 5 ms (hook `Stop` đang 0,94 s, trần 1 s).

## Review Focus

1. Repo chưa `aw init` (không có `.aw/` trong `info/exclude`): `git status` vẫn sạch sau một lệnh. Task 1.
2. Lời từ chối hay stderr lệnh chấm chứa secret: không có trong file log, kể cả khi dòng đó dài. Task 1, 3.
3. `.aw/log` là file, là liên kết, hay không ghi được: lệnh cho đúng mã thoát và đầu ra như khi tắt log. Task 1, 2.
4. Nhiều tiến trình cùng ghi (hook, `aw next`, phiên chấm): mọi dòng vẫn là JSON đọc được. Task 1.
5. Lệnh chấm để lại một tiến trình cháu giữ stderr: engine không chờ nó. Task 3.

## File Structure

| File | Việc |
|---|---|
| `src/aw/journal.py` (mới) | chỗ ghi, `timed`, `attach`, `step`, `refused`, `crash`, `caller`, làm sạch chữ, `export` |
| `src/aw/cli.py` | mở lần đo của lệnh, ghi bước, ghi lỗi, lệnh `log export` |
| `src/aw/adapters/claude.py`, `src/aw/guard.py`, `src/aw/person.py`, `src/aw/checks/registry.py` | quyết định của hook, chỗ từ chối, ngoại lệ bị nuốt |
| `src/aw/judge.py`, `src/aw/reviewer.py`, `src/aw/runner.py` | lượt chấm, rà; lệnh dự án; đuôi stderr của lệnh chấm |
| `tools/log_report.py` (mới), `.gitignore` | đọc; chặn đưa log vào git |
| `tests/engine/test_journal.py`, `tests/engine/test_log_report.py` (mới), `tests/engine/test_e2e.py` | kiểm chứng |
| `docs/guide/cai-dat-va-loi.md`, `PROGRESS.md` | cách lấy log, trạng thái |

---

### Task 1: `aw.journal` ghi được một dòng

**Files:** Create `src/aw/journal.py`; Test `tests/engine/test_journal.py`.

**Interfaces (Produces):**
- `timed(kind: str, name: str, here: Optional[Path] = None, quiet: bool = False) -> ContextManager[Dict[str, Any]]`: đo và ghi một dòng khi đóng; dict trả ra là các trường của dòng đó. `here` chỉ cho lần đo ngoài cùng (chọn chỗ ghi,
  sinh `run`); lần đo ngoài cùng đóng thì trạng thái về rỗng. Không có lần đo ngoài cùng: không ghi. `quiet`: cả lần chạy không có `text`, `said`.
- `move(here: Path) -> None`: đổi chỗ ghi sang repo của `here` (hook biết repo muộn hơn).
- `attach(**fields: Any) -> None`: thêm trường vào lần đo trong cùng đang mở.
- `step(stage: str, kind: str, items: Sequence[str], text: str) -> None`; `refused(error: BaseException) -> None` (thêm `error`, `where`, `codes`, `text`); `crash(error: BaseException, name: str = "") -> None` (ghi ngay một dòng `crash`).
- `unexpected(error: BaseException) -> None`: `crash`, trừ khi là `Refused`, `GitError`, `StateError`.
- `caller(depth: int = 1) -> str`; `codes(texts: Sequence[str]) -> List[str]` (tối đa 20, giữ thứ tự, không trùng).
- Hằng `FORMAT`, `LIMIT`, `TEXT_LIMIT`, `FOLDER = ".aw/log"`, `OFF = "AW_LOG"`.

- [x] **Step 1: Test đỏ.** Tên và điều phải đúng:
  - `test_a_run_leaves_one_line_in_the_main_checkout`: worktree nhánh `aw/2026-01-02-x` → dòng ở `<main>/.aw/log/2026-01-02-x.jsonl`, `kind == "command"`, `work == "2026-01-02-x"`, `ms >= 0`; ở nhánh thường → `repo.jsonl`.
  - `test_git_sees_nothing_in_a_repo_never_set_up`: `git.dirty() == []` sau khi ghi, `info/exclude` không đổi.
  - `test_what_looks_like_a_secret_is_left_out` và `test_personal_data_is_masked`: chữ `text`, `said` có secret, email → không có trong byte của file; dòng lành bên cạnh còn.
  - `test_a_long_text_is_cut` (≤ `TEXT_LIMIT`), `test_a_full_file_is_put_aside` (quá `LIMIT` → `.1.jsonl`, chỉ hai file).
  - `test_a_log_that_cannot_be_written_says_nothing`: `.aw/log` là file; là liên kết → không ngoại lệ, đích liên kết trống.
  - `test_off`: `AW_LOG=0` → không có `.aw`.
  - `test_lines_of_many_processes_do_not_mix`: 6 tiến trình × 200 dòng → 1.200 dòng JSON đọc được.
  - `test_codes_hold_no_word_of_the_repo`: `["INV-005: src/bi_mat.py:3: x", "REQ-12", "work-item", "Tên khách hàng"]` → `["INV-005", "REQ-12", "work-item"]`.
  - `test_a_crash_names_only_places_in_the_engine`: `frames` là `aw/….py:<dòng> <hàm>` hay tên file trần; không có đường dẫn tuyệt đối.
- [x] **Step 2:** `pytest tests/engine/test_journal.py` → FAIL (chưa có module).
- [x] **Step 3:** Viết `journal.py`. Tìm chỗ ghi bằng đọc `.git`, `commondir`, `HEAD`, không gọi git. Khung ngoài engine rút còn tên file; đường dẫn engine suy từ `__file__` để đúng cả trong `.pyz`.
- [x] **Step 4:** test xanh, `test_imports.py -k journal` xanh, `mypy` sạch. **Step 5:** commit.

### Task 2: lệnh, hook và ngoại lệ bị nuốt

**Files:** Modify `src/aw/cli.py`, `src/aw/adapters/claude.py`, `src/aw/guard.py` (`Deny`), `src/aw/person.py` (`_partly`), `src/aw/checks/registry.py` (`_call`); Test `tests/engine/test_journal.py`.

**Interfaces:** Consumes Task 1. Produces: `guard.Deny.at: str` (chỗ tạo, không tham gia so sánh); `cli._called(parsed) -> str` (`"task start"`, `"approve design"`, `"agent claude judge"`); `cli.PERSONAL: FrozenSet[str]` (lệnh của người: chạy `quiet`).

- [x] **Step 1: Test đỏ:**
  - `test_next_leaves_its_step`: `aw next` ở một việc mới → `stage == "plan"`, `step`, `codes`, `items`, `exit == 0`.
  - `test_a_refusal_names_where_it_was_said`: lệnh bị từ chối → `exit == 1`, `error == "Refused"`, `where` khớp `aw/\w+\.py:\d+` và dòng mã đó có thật.
  - `test_what_the_person_types_is_never_kept`: `answer`, `reject … <lý do lạ>` (kể cả khi bị từ chối), rồi `aw next`; và hook `UserPromptExpansion` với `/aw <lời lạ>` → lời lạ không có trong mọi file log.
  - `test_a_crash_is_kept_and_still_raised`: `_run` ném `KeyError` → vẫn ném; có dòng `crash` và dòng `command` `exit == 1`.
  - `test_the_guard_says_which_rule`: `Bash` bị chặn → `decision == "deny"`, `where` ở `aw/guard.py`; `Read` → `allow`; JSON hỏng → `broken` và có `crash`.
  - `test_a_checker_that_fails_leaves_its_place`: checker ném → `crash` có `name` là mã.
  - `test_the_log_changes_nothing_a_command_says`: cùng một lệnh với log bật, tắt, và `.aw/log` là file → cùng mã thoát, cùng đầu ra.
- [x] **Step 2:** chạy, đỏ. **Step 3:** sửa mã. **Step 4:** test xanh; `test_guard*.py`, `test_adapter_claude.py`, `test_person.py`, `test_cli.py`, `test_registry.py` xanh. **Step 5:** commit.

### Task 3: lệnh chấm, lệnh rà, lệnh của dự án

**Files:** Modify `src/aw/judge.py`, `src/aw/reviewer.py`, `src/aw/runner.py`; Test `tests/engine/test_journal.py`.

**Interfaces:** Consumes `timed`, `attach`, `caller`. `judge.execute`, `judge.run`, `reviewer.run`, `runner.execute` giữ nguyên chữ ký và kết quả.

- [x] **Step 1: Test đỏ:**
  - `test_a_judge_that_fails_leaves_its_reason`: lệnh in `hết hạn mức` ra stderr rồi thoát 3 → dòng `judge`, `outcome == "session"`, `cause == "exit:3"`, `said` có `hết hạn mức`; chuỗi secret trong stderr thì không.
  - `test_the_cause_of_each_way_a_judge_fails`: `timeout`, `too-big`, `cannot-start`.
  - `test_a_child_holding_stderr_is_not_waited_for`: tiến trình cháu ngủ 30 s giữ stderr → `execute` về dưới 5 s.
  - `test_a_command_of_the_project_leaves_numbers_only`: `runner.execute` có báo cáo JUnit → `kind == "run"`, `exit`, `tests`, `failed`; đầu ra và tên test không có trong log.
- [x] **Step 2–5:** đỏ → sửa → xanh cùng `test_judge.py`, `test_reviewer.py`, `test_runner.py`, `test_agent_claude.py` → commit.

### Task 4: `aw log export [--full]`

**Files:** Modify `src/aw/journal.py` (`export(here: Path, full: bool) -> str`), `src/aw/cli.py`; Test `tests/engine/test_journal.py`.

- [x] **Step 1: Test đỏ:** `test_the_export_holds_only_codes_and_numbers` (không `text`, `said`, tên việc; trường lạ trong log cũng bị bỏ; dòng đầu `kind == "export"`, `full` sai; `git.dirty() == []`);
  `test_the_full_export_keeps_the_words_and_says_so`; `test_a_broken_line_is_counted`; `test_nothing_to_export_is_refused`.
- [x] **Step 2–5:** đỏ → sửa → xanh → commit.

### Task 5: `tools/log_report.py` và hàng rào git

**Files:** Create `tools/log_report.py`, `tests/engine/test_log_report.py`; Modify `.gitignore`.

**Interfaces:** `report(lines: List[Dict[str, Any]], source: Callable[[str, str], Optional[str]]) -> str` (`source(engine, where)` trả dòng mã); `main(argv: Optional[List[str]] = None) -> int`.

- [x] **Step 1: Test đỏ:** mỗi mục của spec §6 một test với log dựng tay (`test_repeats…`, `test_waits…`, `test_costs…`, `test_denials_show_the_line_of_the_engine`, `test_crashes…`, `test_a_run_cut_short…`);
  `test_a_log_git_would_take_is_refused` (file `x.jsonl` không bị bỏ qua trong một repo → mã 1, không in nội dung); `test_no_log_is_tracked_here` (`git ls-files` không có `aw-log-*`, `.aw/`, hay file `.jsonl` bắt đầu bằng `aw-log/1`; `git check-ignore` nhận cả hai mẫu).
- [x] **Step 2–5:** đỏ → sửa → xanh → commit.

### Task 6: chạy như thật, tài liệu

**Files:** Modify `tests/engine/test_e2e.py`, `docs/guide/cai-dat-va-loi.md`, `PROGRESS.md`.

- [x] E2E `test_e2e_the_log_of_a_work_can_be_taken_home`: trên `.pyz`, `start`, `next`, một lần guard chặn, `log export`; đọc file bằng `log_report.py`; `git status` của cả hai cây sạch.
- [x] Trang hướng dẫn: mục “Lấy log gửi về repo engine”. `PROGRESS.md`: Bước tiếp theo, dòng SP11.
- [x] Toàn bộ unit, mypy, `aw_compiler check`, hai lần dựng cùng sha256, e2e trên `.pyz`. Đo guard và `Stop` có log và `AW_LOG=0`: chênh ≤ 5 ms.
- [x] Một phiên `claude -p` thật ở repo tạm: log có dòng `guard`, `person`, `command`; không có chữ đã gõ.
