# SP4d2 — Giữ dấu duyệt: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `aw next` và `aw status` dừng khi một bản ghi dấu từng commit trong lịch sử của `HEAD` không còn nữa, và chạy tiếp khi nó được trả lại.

**Architecture:** Một module mới `aw.kept_records` so tập bản ghi “đã từng có” (hợp các commit tổ tiên của `HEAD` đụng tới hai vị trí dấu) với tập “hiện có”. Kết quả kiểm sạch được nhớ ở một file cục bộ ngoài git để lần sau chỉ duyệt commit mới. Vòng `loop._step` gọi nó ngay sau `_tampered` và trả một `Step` kiểu `human`.

**Tech Stack:** Python ≥ 3.9, chỉ thư viện chuẩn; `git`; pytest, mypy `--strict`.

**Spec:** `docs/specs/SP4d2-signature.md` (D-132). Khung: `src/aw/approvals.py`, `src/aw/declaration.py` (`_record_of`, `APPROVALS_DIR`), `src/aw/loop.py` (`_step`, `_tampered`), `src/aw/git.py`.

## Global Constraints

- Như Global Constraints của `docs/plans/SP4d1-scan.md` (Python ≥ 3.9, `mypy --strict`, lệnh git bằng danh sách tham số, portable Windows, test không đọc git config của người dùng).
- Định danh bản ghi = sha256 của `json.dumps(record.to_dict(), sort_keys=True, separators=(",", ":"), ensure_ascii=True)` mã hoá UTF-8, dạng `sha256:<hex>`; gồm mọi trường kể cả `signature` và `extra`.
- Vị trí xét: `docs/aw/<việc>/approvals.json` (`WorkDir.rel + "/approvals.json"`) và các tệp `.json` dưới `docs/aw/repo/approvals/` (`declaration.APPROVALS_DIR`).
- Bản ghi hỏng hay không đọc được ở bất kỳ commit nào: bỏ qua, không làm phép kiểm đổ, không tính là “từng có”.
- Thông báo chỉ nêu `target`, `kind`, `at` và tên tệp; không bao giờ `by`, `note`, `parts`, `values` (INV-015).
- Mỗi task xong: `.venv/bin/pytest tests --ignore=tests/engine/test_e2e.py && .venv/bin/mypy` sạch, commit kèm dòng `Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>`, sửa `PROGRESS.md` mục Bước tiếp theo, push `v2`.

## Review Focus

1. Một tệp dấu hỏng ở commit cũ (JSON cụt, `kind` lạ) — bỏ qua, không đổ `aw next` (Task 2).
2. Repo clone nông (`--depth`): lịch sử bị cắt thì “từng có” nhỏ đi, không được chặn giả (Task 2).
3. Dấu của việc B (nhánh khác) không chặn việc A (Task 2).
4. Xoá cả tệp `approvals.json`, hay xoá một dòng chưa commit ở cây làm việc — cũng bị bắt, vì engine đọc file trên đĩa (Task 2).
5. `.aw/records-checked.json` trỏ commit đã rebase đi mất, hay bị sửa tay thành `HEAD` — không báo giả khi sạch; `--full` bắt khi cache nói dối (Task 3, 4).

## Chỗ plan tự đặt thêm (người xem khi duyệt plan)

1. **Nhớ lần kiểm sạch ở `.aw/records-checked.json` (cục bộ, git bỏ qua), không ở `state.json`** (lệch spec §5.3). Lý do: `state.json` được commit; ghi commit `HEAD` vào đó làm mỗi `aw next` thêm một commit, và commit ấy làm `HEAD` đổi tiếp. Mức tin như nhau (cùng user với agent, spec §7.4).
2. **`approvals.json` so theo file trên đĩa**, không theo cây `HEAD` (tinh chỉnh spec §5.2): engine đọc chính file đó (`checks.build`), nên xoá một dòng chưa commit đã làm dấu cũ sống lại. Tệp dấu lời khai so theo cây `HEAD` (engine đọc chúng ở commit).
3. **`Step.stage` của phát hiện là stage đầu của hợp đồng** (`ctx.contract.stage_ids()[0]`), `kind="human"`, `items=["<target>@<at>"…]`; JSON của `next` và `status` đã mang `items`, không thêm trường.
4. **`aw status --full`** = xoá `.aw/records-checked.json` của từng việc trước khi xem; không đường mã riêng.
5. **`peek` cũng ghi file nhớ** (không phải trạng thái repo; `.aw/` ngoài git).

## File Structure

| File | Việc |
|---|---|
| `src/aw/approvals.py` | thêm `identity(record)`, đọc dung thứ `records_in_file(raw)` |
| `src/aw/declaration.py` | đổi `_record_of` thành `record_of` (công khai), giữ nguyên hành vi |
| `src/aw/kept_records.py` (mới) | `Missing`, `check`, đọc lịch sử, file nhớ |
| `src/aw/loop.py` | cổng ở `_step` |
| `src/aw/cli.py` | `status --full` |
| `tests/engine/test_kept_records.py` (mới) | task 1–3 |
| `tests/engine/test_loop_kept.py` (mới) | task 4 |
| `tests/engine/test_e2e.py`, `tests/engine/e2e_driver.py` | kịch bản trên `.pyz` (task 5) |

### Task 1: Định danh và đọc dung thứ

**Files:** Modify `src/aw/approvals.py`, `src/aw/declaration.py`; Test `tests/engine/test_approvals.py`.

**Interfaces:**
- Produces: `approvals.identity(record: Record) -> str`; `approvals.records_in_file(raw: bytes) -> List[Record]` (hình `approvals.json`; hỏng hay sai hình → `[]`, bản ghi sai hình trong danh sách bị bỏ, các bản còn lại giữ); `declaration.record_of(raw: bytes, name: str) -> Optional[approvals.Record]` (tên cũ `_record_of`, sửa mọi chỗ gọi).

- [ ] **Step 1: Test đỏ** trong `test_approvals.py`: `test_identity_is_stable_across_key_order` (cùng bản ghi dựng hai thứ tự `extra` → cùng `identity`, bắt đầu `sha256:`); `test_identity_changes_with_any_field` (đổi `at`, `signature`, một khoá `extra` → định danh khác); `test_records_in_file_skips_bad_records` (file có 2 bản ghi tốt và 1 có `kind` lạ → 2; JSON cụt → `[]`; `format` sai → `[]`).
- [ ] **Step 2:** chạy `pytest tests/engine/test_approvals.py -k "identity or records_in_file"`; mong đợi FAIL (chưa có hàm).
- [ ] **Step 3:** cài hai hàm ở `approvals.py` (dùng `Record.from_dict`, bắt `ValueError`/`TypeError`); đổi tên `_record_of` ở `declaration.py:731` và các chỗ gọi.
- [ ] **Step 4:** chạy cả `tests/engine/test_approvals.py tests/engine/test_declaration.py` và `mypy`; mong đợi sạch.
- [ ] **Step 5:** commit `feat: định danh bản ghi dấu và đọc dung thứ (SP4d2 task 1)`.

### Task 2: `kept_records.check` — kiểm từ đầu lịch sử

**Files:** Create `src/aw/kept_records.py`; Test `tests/engine/test_kept_records.py`.

**Interfaces:**
- Consumes: Task 1; `Git.head`, `Git.run`, `Git.show`, `Git.ls`, `Git.tree`.
- Produces:
  - `@dataclass(frozen=True) class Missing: target: str; kind: str; at: str; file: str` (có `label() -> str` = `"<target>@<at>"`).
  - `check(git: Git, work_rel: str, since: Optional[str] = None) -> Tuple[List[Missing], str]`: trả danh sách bản ghi thiếu (sắp theo `at`, `target`, `file`) và commit `HEAD` đã kiểm. `since=None` kiểm từ đầu (Task 3 dùng `since`).

Thuật toán (người làm chọn cách đọc cho nhanh, cache theo id tree của thư mục dấu và id blob của `approvals.json`): `ever` = hợp bản ghi (theo `identity`) của mọi commit trong `git log --format=%H HEAD -- <work_rel>/approvals.json docs/aw/repo/approvals` (đọc cả hai vị trí ở mỗi commit đó). `now` = bản ghi của file `approvals.json` **trên đĩa** (`git.root / work_rel / "approvals.json"`) ∪ bản ghi tệp dấu lời khai ở cây `HEAD`. Thiếu = `ever − now`, mỗi bản ghi thiếu mang `file` = nơi nó từng ở (`approvals.json` hay tên tệp lời khai) ở commit gần nhất có nó.

- [ ] **Step 1: Test đỏ** (`test_kept_records.py`, dựng lịch sử bằng fixture `repo` và `Git.commit`; mỗi test là một hình lịch sử):
  - `test_nothing_missing_in_a_clean_history` → `([], head)`.
  - `test_deleting_the_newest_declaration_record_file_is_found` (thêm hai tệp dấu cho cùng `target`, commit, xoá tệp mới, commit) → một `Missing` có `target` và `kind` đúng; sau `git revert` commit xoá → `[]`.
  - `test_deleting_a_line_of_approvals_json_is_found_even_uncommitted` (xoá dòng khỏi file trên đĩa, chưa commit) → một `Missing`; trả dòng lại → `[]`.
  - `test_deleting_the_whole_approvals_file_is_found`.
  - `test_editing_a_record_is_a_loss_of_the_old_one` (đổi `digest` của một bản ghi, commit) → một `Missing` (bản cũ).
  - `test_adding_records_is_never_a_loss`.
  - `test_a_broken_record_file_in_old_history_is_ignored` (commit cũ có `approvals.json` cụt) → không ném, không `Missing` vì nó.
  - `test_other_works_records_on_another_branch_do_not_count` (dấu của việc B chỉ ở nhánh khác) → `[]` cho việc A.
  - `test_squash_and_rebase_keep_records` (nhánh việc squash vào đích; rebase lên đích đã đi tiếp) → `[]`.
  - `test_merge_where_one_side_deleted_a_file_but_the_other_kept_it` → `[]` khi tệp còn ở cây gộp.
  - `test_shallow_history_does_not_invent_losses` (`git clone --depth 1` một repo có dấu ở lịch sử sâu) → `[]`.
  - `test_message_fields_hold_no_person_data` (`Missing` không có trường `by`, `note`; `label()` chỉ có `target` và `at`).
- [ ] **Step 2:** chạy `pytest tests/engine/test_kept_records.py`; mong đợi FAIL (module chưa có).
- [ ] **Step 3:** cài `kept_records.py` theo thuật toán trên, `mypy --strict` sạch; không dùng shell, không in giá trị †.
- [ ] **Step 4:** chạy lại file test; mong đợi PASS cả 12.
- [ ] **Step 5:** commit `feat: kiểm dấu từng có phải còn (SP4d2 task 2)`.

### Task 3: Kiểm tăng dần và file nhớ

**Files:** Modify `src/aw/kept_records.py`; Test `tests/engine/test_kept_records.py`.

**Interfaces:**
- Consumes: Task 2.
- Produces: `CHECKED_FILE = ".aw/records-checked.json"`; `checked(git: Git) -> Optional[str]` (commit đã nhớ; không có file, hỏng, hay không phải commit → `None`); `remember(git: Git, commit: str) -> None` (ghi nguyên tử bằng `state.write_atomic`; lỗi ghi bị nuốt, chỉ làm lần sau kiểm lại); `forget(git: Git) -> None`; `verify(git: Git, work_rel: str) -> List[Missing]` = `check` với `since=checked(git)` khi nó còn là tổ tiên của `HEAD`, ngược lại từ đầu; ghi `remember` chỉ khi kết quả rỗng.
- Với `since`: duyệt `git log since..HEAD`; “từng có” gộp thêm bản ghi **hiện có** ở `since` (cả hai vị trí, cùng luật đọc như Task 2).

- [ ] **Step 1: Test đỏ:**
  - `test_clean_check_is_remembered` (`verify` sạch → `checked(git) == head`).
  - `test_a_loss_is_not_remembered` (có `Missing` → `checked` giữ giá trị cũ).
  - `test_deletion_after_the_remembered_commit_is_found_without_rereading_old_history` (nhớ xong, thêm rồi xoá một dấu ở commit sau → bắt được; đếm số lần `Git.show` thấp hơn kiểm từ đầu trên lịch sử dài 30 commit).
  - `test_a_remembered_commit_no_longer_an_ancestor_triggers_a_full_check` (rebase làm commit nhớ mất; dấu đã xoá trước đó vẫn bắt được; không báo giả khi sạch).
  - `test_a_forged_cache_cannot_hide_a_loss_found_by_full_check` (sửa tay file nhớ thành `HEAD` sau khi mất dấu: `verify` có thể bỏ sót, nhưng `forget` rồi `verify` bắt được).
  - `test_damaged_cache_file_means_no_cache` (JSON cụt → `checked` là `None`, không ném).
  - `test_cache_file_is_ignored_by_git` (`Git.dirty()` không liệt kê file nhớ).
- [ ] **Step 2:** chạy `-k "remembered or cache"`; mong đợi FAIL.
- [ ] **Step 3:** cài các hàm trên; `verify` là điểm vào duy nhất của Task 4.
- [ ] **Step 4:** chạy cả file test và `mypy`; mong đợi sạch.
- [ ] **Step 5:** commit `feat: kiểm dấu tăng dần, file nhớ ngoài git (SP4d2 task 3)`.

### Task 4: Cổng ở `aw next`, `aw status`

**Files:** Modify `src/aw/loop.py` (`_step` sau `_tampered`), `src/aw/cli.py` (`status --full`); Test `tests/engine/test_loop_kept.py`, `tests/engine/test_cli.py`.

**Interfaces:**
- Consumes: `kept_records.verify`, `kept_records.forget`, `Missing.label()`.
- Produces: hàm `loop._lost(ctx: Context) -> Optional[Step]`: không có gì thiếu → `None`; có → `Step(<stage đầu của hợp đồng>, "human", [m.label() …], text)`; `text` tiếng Việt: nêu số dấu mất và với mỗi dấu `target`, `kind`, `at`, tên tệp, rồi cách trả (`git checkout <commit> -- <tệp>` hay `git revert <commit>`, kèm commit làm mất khi `git log -1 -- <tệp>` tìm được) và “thu hồi một dấu là bản ghi `reject`, không phải xoá”. Chạy ở cả `next` và `peek`. Lỗi git/đọc trong lúc kiểm (`GitError`, `OSError`) không chặn: bỏ qua phép kiểm, thêm một cảnh báo vào `Step.warnings` của bước thường (một dòng).
- `aw status --full`: cờ mới; với mỗi việc có worktree, gọi `kept_records.forget` trước khi `_peek`.

- [ ] **Step 1: Test đỏ** (`test_loop_kept.py`, dựng việc bằng helper của `test_loop.py`):
  - `test_next_stops_when_a_record_file_was_deleted` → `Step.kind == "human"`, `items` chứa `target@at`, `text` chứa tên tệp và chữ “reject”; không stage nào chạy (không ghi gì vào `state.json`, không commit mới).
  - `test_peek_gives_the_same_stop_and_writes_nothing_in_git` (`git status` sạch sau `peek`).
  - `test_next_goes_on_after_the_record_is_restored`.
  - `test_message_has_no_email_note_or_values` (bản ghi có `by.email`, `note`, `values` đặt chuỗi dò → không có trong `text`, `items`, JSON).
  - `test_a_git_error_in_the_check_does_not_stop_the_work` (làm `kept_records.verify` ném `GitError` bằng monkeypatch → bước thường kèm cảnh báo).
  - `test_status_json_items_carry_the_missing_record` và `test_status_full_ignores_a_forged_cache` (ở `test_cli.py`).
- [ ] **Step 2:** chạy hai file; mong đợi FAIL.
- [ ] **Step 3:** cài `_lost`, nối vào `_step` ngay sau `_tampered`; thêm `--full` ở `cli.py`.
- [ ] **Step 4:** chạy cả bộ unit (`pytest --ignore=tests/engine/test_e2e.py`) và `mypy`; mong đợi sạch (bộ test cũ không bị chặn giả: các test cũ không xoá dấu).
- [ ] **Step 5:** commit `feat: aw next và status dừng khi mất dấu duyệt (SP4d2 task 4)`.

### Task 5: Test canh, e2e, tài liệu, rà

**Files:** Test `tests/engine/test_kept_records.py` (canh), `tests/engine/e2e_driver.py`, `tests/engine/test_e2e.py`; Modify `PROGRESS.md`, `docs/specs/SP3a-data.md` §5.7, `docs/specs/SP4d2-signature.md`.

- [ ] **Step 1: Test canh** `test_no_code_path_deletes_or_rewrites_approval_records`: quét `src/aw/*.py`, mọi chỗ ghi vào `approvals.json` hay `APPROVALS_DIR` (gọi `unlink`, `remove`, `write_atomic`, `write_text` với đường dẫn đó) chỉ nằm trong `approvals.append`, `approvals.appended` (qua `store`) và `declaration.approve`; thêm nơi khác thì test đỏ và nói rõ chỗ.
- [ ] **Step 2: e2e trên `.pyz`** (`e2e_driver.py` standalone): dựng việc, duyệt lời khai, xoá tệp dấu lời khai mới nhất, commit; `aw next` in lời chặn có tên tệp và thoát 0; `git revert HEAD`; `aw next` chạy tiếp. Chạy: `python tools/build.py --out dist/aw.pyz && AW_PYZ=dist/aw.pyz pytest tests/engine/test_e2e.py -k kept`; mong đợi PASS.
- [ ] **Step 3: Tài liệu.** SP3a §5.7: thay đoạn “Giới hạn đã chấp nhận (D-093)” bằng “đã đóng ở SP4d2 (D-132); chữ ký còn hoãn”. Spec SP4d2: sửa §5.3 và §7.4 cho khớp mục 1 và 2 của “Chỗ plan tự đặt thêm” (ghi `D-133` nếu người duyệt plan đổi gì).
- [ ] **Step 4: Rà cả nhánh** bằng một agent mới (model mạnh nhất) trên `git diff <commit đầu plan>..HEAD`, theo mẫu D-121; sửa mỗi lỗi Important có test đỏ trước.
- [ ] **Step 5:** chạy toàn bộ: `pytest --ignore=tests/engine/test_e2e.py`, `mypy`, `python -m aw_compiler check --root interface`, build hai lần cùng sha256. Ghi kết quả vào `docs/decisions.md` (D-134), sửa `PROGRESS.md` (còn: người thử repo thật; chữ ký chưa gán lát), commit, push `v2`.
