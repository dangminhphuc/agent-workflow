# SP4c2 — `deploy`, `sync`, `comment`, `import`: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `aw.pyz` đi từ báo cáo `merge` đã duyệt tới việc xong: người đặt `Release: no`, xác nhận, tự merge; máy nhận ra merge và ghi `delivery-result.md` lên `aw-records`. Thêm `aw sync`, `aw comment`, `aw import`, `aw start --from`.

**Architecture:** Mỗi việc một module nhỏ: nhánh đích (`aw.target`), kéo nhánh đích (`aw.sync`), nhận ra merge (`aw.merged`), nhánh ghi chép (`aw.records`), góp ý (`aw.comments`), nhập (`aw.importing`). Checker ở `aw.checks.deploy`. `aw.loop` thêm cổng của `deploy`, giống cổng của `verify`. Mọi lệnh git mới là phương thức của `aw.git.Git`.

**Tech Stack:** Python ≥ 3.9, chỉ thư viện chuẩn; `git`; pytest, mypy `--strict`.

**Spec:** `docs/specs/SP4c2-deploy-sync-comment-import.md` (D-113). Luật: `interface/stages/06-deploy.md`, `interface/invariants.md`. Dữ liệu: `docs/specs/SP3a-data.md` §5.1, §5.4, §5.7.

## Global Constraints

- Như Global Constraints của `docs/plans/SP4b2-implement.md` và `docs/plans/SP4c1-verify.md`.
- Lệnh git chỉ qua `Git._checked` / `Git.run` với danh sách tham số; tên nhánh luôn đưa vào dưới dạng ref đầy đủ (`refs/remotes/origin/<Target>`, `refs/heads/<nhánh>`), không bao giờ là tham số tự do đứng đầu.
- Remote duy nhất là `origin`. Lệnh mạng (`fetch`, `push`) chạy với `GIT_TERMINAL_PROMPT=0`, `FETCH_TIMEOUT = 120` giây; hỏng thì báo nguyên lời git (đã qua `scan_secrets`), không treo, không ném lỗi lạ.
- Phiên bản thay đổi luôn là `Git.change_version(commit)`; so merge theo phiên bản, không theo mã commit.
- Mọi chữ người đưa vào (`aw comment`, `aw import`) qua `scan_secrets` trước khi ghi; có secret thì không ghi gì, chỉ in loại và số dòng.
- Worktree tạm (`aw-records`) luôn bị xoá, cả khi lỗi.
- Mỗi task xong: `.venv/bin/pytest tests && .venv/bin/mypy` sạch, commit kèm dòng ghi công của phiên, sửa `PROGRESS.md` mục Bước tiếp theo, push `v2`.

## Review Focus

1. Người merge cục bộ mà chưa push — `next` nói “chưa thấy merge trên `origin/<Target>`; đã push chưa?”, kèm thời điểm fetch cuối (Task 6).
2. Tên nhánh đích có `/` (`release/1.2`) hay chữ có dấu — fetch, kiểm chứa, merge, nhận ra merge đều chạy đúng (Task 2).
3. Agent gọi `aw next`, `aw task done`, `aw save` khi `sync` đang dở (có `MERGE_HEAD`) — từ chối, nói chạy `aw sync --continue` hay `--abort`; không commit nửa merge (Task 5).
4. Góp ý dán vào có CRLF, BOM, ký tự điều khiển, rỗng, hay rất dài — chuẩn hoá; rỗng bị từ chối; quá `COMMENT_LIMIT` bị từ chối (Task 8).
5. `aw-records` có trên `origin` mà chưa có cục bộ, hay người khác đẩy trước (non-fast-forward) — fetch rồi ghi lên trên, thử lại một lần, không ghi đè lịch sử (Task 7).

## Chỗ plan tự đặt thêm (người xem khi duyệt plan)

1. `comments.md` có khuôn trong `ARTIFACT_FILES` để dùng chung đường lưu, nhưng không phải artifact của contract: không có phiên bản ở `state.artifacts`, không ai `approve` nó.
2. Sau `sync`, máy ghi `state.other["sync"] = {"target_head": <commit>, "merge": <commit>}`; `CAP-plan-01` đòi `Base` bằng `target_head` khi khoá này có, và xoá khoá khi `work-item` được duyệt với `Base` đó.
3. Yêu cầu mở lại do máy ghi có `by: "machine"`, `because` là `CMT-n` hay `SYNC` (máy ghi thẳng, không qua `aw reopen` nên không bị luật `_CAUSE` chặn).
4. `COMMENT_LIMIT = 20000` ký tự sau chuẩn hoá; `IMPORT_LIMIT = 1_000_000` byte.
5. `aw-records` được ghi bằng worktree tạm ở `.aw/records/<việc>`, không đụng worktree của việc.
6. `next` chỉ fetch ở hai chỗ của spec §5.3 và ở bước nhận ra merge; `aw status` không fetch.

## File Structure

```
src/aw/formats/delivery.py   khuôn delivery.md, delivery-result.md
src/aw/formats/comments.py   khuôn comments.md
src/aw/target.py             fetch nhánh đích, kiểm nhánh việc chứa nó
src/aw/sync.py               aw sync, --continue, --abort
src/aw/merged.py             nhận ra merge (spec §5.2.2)
src/aw/records.py            nhánh aw-records: tạo, ghi, đẩy
src/aw/comments.py           aw comment, quyết CMT, CMT còn chặn
src/aw/importing.py          aw import
src/aw/checks/deploy.py      CAP-deploy-01, 03, 04
sửa: git.py, formats/__init__.py, store.py, state.py (không đổi khuôn), checks/plan.py, checks/registry.py,
     loop.py, commands.py, packages.py, work.py, cli.py, .github/workflows (nếu cần)
tests/engine/: test_target.py, test_sync.py, test_merged.py, test_records.py, test_comments.py, test_importing.py,
     test_checks_deploy.py, test_loop_deploy.py, deploy_data.py; mở rộng test_git.py, test_formats.py,
     test_cli.py, test_work.py, test_loop_verify.py, test_e2e.py
```

---

### Task 1: CI Windows xanh — BỎ QUA theo D-139 (2026-12-10)

**Không làm.** Windows đã bỏ khỏi matrix CI (D-139, D-140); CI hiện chỉ Ubuntu với 3.x (D-146). Giữ mục này để tra lịch sử; khi SP4d4 đưa Windows trở lại (D-141 đã có wrapper) thì mở lại như việc riêng.

- [~] **Step 1–5:** bỏ qua (xem trên). Không ghi gì vào `PROGRESS.md` cho mục này.

### Task 2: Lệnh git mới

**Files:** Modify `git.py`; Test `test_git.py`.

**Interfaces — Produces** (phương thức của `Git`):
- `fetch(ref: str, timeout: int = FETCH_TIMEOUT) -> Optional[str]`: `git fetch origin <ref>`; None khi đạt, chuỗi lỗi (đã quét secret) khi hỏng. Không có `origin` → chuỗi lỗi “repo không có remote `origin`”.
- `has_origin() -> bool`.
- `is_ancestor(old: str, new: str) -> bool`.
- `parents(commit: str) -> List[str]`; `author(commit: str) -> Tuple[str, str]` (tên, email).
- `first_parent_since(tip: str, base: Optional[str]) -> List[str]`: commit trên đường cha thứ nhất của `tip`, mới tới cũ, dừng ở `base` (không gồm); `base` None thì tới gốc.
- `blob(commit: str, path: str) -> Optional[Tuple[str, str]]`: (mode, mã blob), None khi file vắng.
- `merge(ref: str) -> List[str]`: `git merge --no-ff --no-edit <ref>`; trả danh sách file xung đột (rỗng khi merge xong).
- `merging() -> bool` (có `MERGE_HEAD`); `unmerged() -> List[str]` (`git ls-files -u -z`, bỏ trùng); `merge_commit(message: str) -> str`; `merge_abort() -> None`.
- `push(local: str, remote: str) -> Optional[str]`: `git push origin <local>:<remote>`; None khi đạt.
- Lệnh mạng chạy với `GIT_TERMINAL_PROMPT=0` và `timeout`; quá giờ → chuỗi lỗi, tiến trình bị giết.

- [ ] **Step 1: Test** — `test_fetch_without_origin_says_so`; `test_fetch_from_bare_origin`; `test_fetch_branch_with_slash` (`release/1.2`); `test_is_ancestor`; `test_first_parent_since_stops_at_base`; `test_blob_absent_is_none`; `test_merge_clean_makes_merge_commit` (2 cha); `test_merge_conflict_lists_files_and_leaves_merge_head`; `test_unmerged_then_commit`; `test_merge_abort`; `test_push_rejected_non_fast_forward_returns_text`.
- [ ] **Step 2:** → FAIL. **Step 3:** Hiện thực. **Step 4:** `pytest`, `mypy` → đạt.
- [ ] **Step 5:** Commit `feat(aw): lệnh git cho nhánh đích và merge (SP4c2 Task 2)`, push.

### Task 3: Khuôn `delivery`, `delivery-result`, `comments`; trường người; nhãn lát

**Files:** Create `formats/delivery.py`, `formats/comments.py`; Modify `formats/__init__.py`, `store.py` (`_check_machine`), `commands.py` (`HUMAN_FIELDS`); Test `test_formats.py`, `test_store.py`.

**Interfaces — Produces:**
- `DELIVERY: FileSpec` (`kind="delivery"`, `title="Delivery"`): head `Release`† (`values=("yes", "no")`, mặc định `none`; `no` phải có lý do sau `: `), `Environment` (không bắt buộc); section `Rollback` (văn tự do, bắt buộc).
- `DELIVERY_RESULT: FileSpec` (`kind="delivery-result"`, `title="Delivery result"`): head `Merged version`, `Merge commit`, `Merged by`, `Detected` (`fast-forward`, `merge-commit`, `content`), `Commit author`, `Mismatch` (không bắt buộc), `Released version` (mặc định `none`). Chỉ máy ghi.
- `COMMENTS: FileSpec` (`kind="comments"`, `title="Comments"`): mục `CMT` `counted`, `quote` (nguyên văn), trường `Author`, `Link`, `Location` (mặc định `unknown`), `Proposed` (`question`, `code`, `requirement`, `unknown`), `Decision`† (`fix`, `skip`, `reply`; mặc định `none`; `skip` có lý do), `Reply` (không bắt buộc).
- `ARTIFACT_FILES` thêm `delivery.md`, `comments.md`. `spec_for("delivery-result.md")` trả `DELIVERY_RESULT` (chỉ dùng ở `aw-records`).
- `store._check_machine`: agent không đổi được nguyên văn `CMT-n`, không thêm hay xoá mục `CMT`, không ghi `Release`, `Decision`.
- `HUMAN_FIELDS` thêm `("Release", HEAD): "delivery"`, `("Decision", "CMT"): "comments"`. `set_field` cho `Release` nhận `yes` và `no: <lý do>`; cho `Decision` nhận `fix` (chỉ khi `Proposed` là `code` hay `requirement`), `reply`, `skip: <lý do>`.

- [ ] **Step 1: Test** — `test_delivery_round_trips`; `test_release_no_needs_reason`; `test_delivery_result_round_trips`; `test_comments_round_trips`; `test_agent_cannot_change_comment_quote`; `test_agent_cannot_add_cmt_item`; `test_agent_cannot_write_release`; `test_agent_cannot_write_decision`; `test_set_decision_fix_refused_for_question`; `test_set_decision_skip_needs_reason`.
- [ ] **Step 2:** → FAIL. **Step 3:** Hiện thực. **Step 4:** `pytest`, `mypy` → đạt.
- [ ] **Step 5:** Commit `feat(aw): khuôn delivery và comments (SP4c2 Task 3)`, push.

### Task 4: Nhánh đích; cổng trước khi rà

**Files:** Create `target.py`; Modify `loop.py` (`_verify_gate`); Test `test_target.py`, `test_loop_verify.py`.

**Interfaces — Consumes:** `Git.fetch`, `Git.is_ancestor`, `Git.has_origin` (Task 2); `work.target_refs`, `work._last_fetch`.
**Interfaces — Produces:**
- `target.name(ctx) -> str`: `Target` ở đầu `work-item.md`.
- `target.ref(ctx) -> str`: `refs/remotes/origin/<Target>`.
- `Fetched(head: Optional[str], error: Optional[str], last_fetch: Optional[str])`.
- `target.refresh(ctx) -> Fetched`: fetch, rồi đầu ref. Fetch hỏng → dùng ref đã có, `error` mang lý do. Không có `origin` hay không có ref → `head` None.
- `target.behind(ctx, fetched: Fetched) -> bool`: đầu nhánh đích không phải tổ tiên của `HEAD` nhánh việc.
- `_verify_gate`: trước `review.open_round`, khi `act`: `refresh`; `head` None → bước `human` nói lý do; `behind` → bước `work` “nhánh đích đã đi tiếp: chạy `aw sync`”. Khi `peek`: không fetch, dùng ref đã có.

- [ ] **Step 1: Test** — `test_refresh_reads_origin_after_fetch`; `test_refresh_offline_uses_old_ref_and_says_when`; `test_refresh_without_origin`; `test_behind_true_when_target_moved`; `test_verify_asks_sync_before_opening_round` (không mở `review/1.md`); `test_verify_opens_round_when_up_to_date`; `test_peek_does_not_fetch`.
- [ ] **Step 2:** → FAIL. **Step 3:** Hiện thực. **Step 4:** `pytest`, `mypy` → đạt.
- [ ] **Step 5:** Commit `feat(aw): kiểm nhánh việc chứa nhánh đích (SP4c2 Task 4)`, push.

### Task 5: `aw sync`

**Files:** Create `sync.py`; Modify `cli.py`, `checks/plan.py` (`plan_01`), `loop.py` (từ chối khi đang merge), `commands.py` (`save` từ chối khi đang merge trừ `change.md`), `taskcmd.py` (`task done` từ chối khi đang merge); Test `test_sync.py`, `test_checks_plan.py`, `test_cli.py`.

**Interfaces — Consumes:** `target.refresh`, `Git.merge`, `Git.unmerged`, `Git.merge_commit`, `Git.merge_abort` (Task 2, 4); `loop.add_reopen`; `CHANGE` `## Outside plan`.
**Interfaces — Produces:**
- `sync.start(work) -> str`: cây sạch (`git.dirty()` rỗng) và không đang merge, rồi `refresh` và `merge(target.ref)`. Merge xong → `_finish`. Xung đột → ghi `state.other["sync_conflicts"] = [file…]`, trả lời in danh sách file và lệnh kế.
- `sync.continue_(work) -> str`: đang merge; `unmerged()` rỗng; không file nào trong `sync_conflicts` có dòng bắt đầu bằng `<<<<<<<`, `=======`, `>>>>>>>`; mỗi file có dòng ở `## Outside plan` của `change.md` đã lưu. Thiếu → `Refused` nêu file. Đủ → `_finish`.
- `sync.abort(work) -> str`: `merge_abort`, xoá `sync_conflicts`.
- `_finish`: commit merge; trong cùng commit trạng thái: `proposed_base` = đầu nhánh đích, `other["sync"] = {"target_head", "merge"}`, xoá `sync_conflicts`, thêm `Reopen("plan", "SYNC", "nhánh đích đi tiếp tới <commit>", "machine", …)`.
- `plan_01`: có `other["sync"]` thì `Base` phải bằng `target_head`; khoá bị xoá khi `work-item` được duyệt với `Base` đó.
- `aw next`, `aw task done`, `aw save` (trừ `change.md`) khi `Git.merging()` → `Refused("đang sync dở: …aw sync --continue hay --abort")`.
- CLI: `aw sync [--continue | --abort]` (agent).

- [ ] **Step 1: Test** — `test_sync_refuses_dirty_tree`; `test_sync_clean_merge_reopens_plan_with_new_base`; `test_sync_conflict_lists_files`; `test_continue_refuses_unmerged`; `test_continue_refuses_conflict_markers`; `test_continue_refuses_undeclared_file`; `test_continue_finishes_when_declared`; `test_abort_restores_branch`; `test_next_refused_while_merging`; `test_plan_01_wants_synced_base`; `test_files_from_target_not_counted_as_agent_edits` (sau khi `Base` mới được duyệt, `implement` không đòi khai file chỉ đến từ nhánh đích).
- [ ] **Step 2:** → FAIL. **Step 3:** Hiện thực. **Step 4:** `pytest`, `mypy` → đạt.
- [ ] **Step 5:** Commit `feat(aw): aw sync (SP4c2 Task 5)`, push.

### Task 6: Nhận ra merge

**Files:** Create `merged.py`; Test `test_merged.py`, `deploy_data.py` (dựng repo có `origin` trần và các kiểu merge).

**Interfaces — Consumes:** `Git.first_parent_since`, `Git.parents`, `Git.blob`, `Git.author`, `Git.changed`, `Git.change_version`, `Git.is_ancestor`.
**Interfaces — Produces:**
- `Merge(commit: str, detected: str, merged_version: str, author: Tuple[str, str], mismatch: Optional[str])`; `detected` ∈ `fast-forward`, `merge-commit`, `content`.
- `merged.find(git: Git, tip: str, base: Optional[str], reviewed: str, version: str) -> Optional[Merge]`: `tip` là đầu nhánh đích; `reviewed` là commit được rà (`evidence/review.json`), `version` là `Change version` của báo cáo. Ba đường theo spec §5.2.2, dừng ở đường đầu tiên khớp:
  - (0) `reviewed` là tổ tiên của `tip` → commit đầu tiên (cũ nhất) trên `first_parent_since(tip, base)` có `reviewed` là tổ tiên và có `change_version` = `version`; không commit nào có đúng phiên bản → `Merge(…, mismatch=<phiên bản của commit đầu tiên chứa reviewed>)`.
  - (a) commit merge trên `first_parent_since(tip, base)` có một cha mang `change_version` = `version` → `merge-commit`.
  - (b) commit trên `first_parent_since(tip, base)`, mới tới cũ, mà mọi file của `changed(base, reviewed)` có `blob` bằng ở `reviewed` (file `D` vắng) → `content`, `merged_version` = `version`.
- `merged.differing(git, tip, base, reviewed) -> List[str]`: file của thay đổi mà ở `tip` khác `reviewed` (để báo khi chưa thấy).

- [ ] **Step 1: Test** — `test_fast_forward`; `test_fast_forward_with_docs_aw_commits_after_review`; `test_no_ff_merge`; `test_merge_commit_whose_parent_is_after_review_with_docs_aw_only`; `test_squash`; `test_rebase`; `test_squash_then_same_file_edited_later` (vẫn thấy qua (b)); `test_deleted_file_must_be_absent`; `test_not_merged_lists_differing_files`; `test_merged_with_extra_commit_after_review_is_mismatch`; `test_author_is_commit_author`.
- [ ] **Step 2:** → FAIL. **Step 3:** Hiện thực. **Step 4:** `pytest`, `mypy` → đạt.
- [ ] **Step 5:** Commit `feat(aw): nhận ra merge (SP4c2 Task 6)`, push.

### Task 7: Nhánh `aw-records`

**Files:** Create `records.py`; Test `test_records.py`.

**Interfaces — Consumes:** `Git.fetch`, `Git.push`, `Git.add_detached_worktree`, `Git.drop_worktree`/`remove_worktree`, `Git.commit`; `DELIVERY_RESULT` (Task 3); `scan_secrets`.
**Interfaces — Produces:**
- `RECORDS_BRANCH = "aw-records"`.
- `records.write(git: Git, work_name: str, files: Mapping[str, str], message: str) -> Optional[str]`: ghi `docs/aw/<việc>/<file>` lên `aw-records` và đẩy. Thứ tự: fetch `aw-records` (không có trên `origin` thì bỏ qua); lấy đầu từ `refs/remotes/origin/aw-records`, không có thì `refs/heads/aw-records`, không có cả hai thì tạo orphan (commit gốc rỗng); worktree tạm `.aw/records/<việc>`; ghi, commit; cập nhật `refs/heads/aw-records`; push. Push bị từ chối vì người khác đẩy trước → fetch, làm lại một lần. Trả None khi đã đẩy, chuỗi lỗi khi chưa (commit cục bộ vẫn giữ).
- `records.pushed(git, work_name, rel) -> bool`: file có trên `refs/remotes/origin/aw-records` sau fetch.
- `records.read(git, work_name, rel) -> Optional[str]`: đọc từ `refs/heads/aw-records`.

- [ ] **Step 1: Test** — `test_creates_orphan_branch_first_time` (không có cha, không có file nào khác); `test_writes_on_top_of_origin_branch`; `test_retries_once_after_rejected_push`; `test_push_fails_keeps_local_commit_and_says_why`; `test_temp_worktree_removed_on_error`; `test_refuses_secret_in_file`; `test_work_tree_untouched` (worktree của việc không đổi).
- [ ] **Step 2:** → FAIL. **Step 3:** Hiện thực. **Step 4:** `pytest`, `mypy` → đạt.
- [ ] **Step 5:** Commit `feat(aw): nhánh aw-records (SP4c2 Task 7)`, push.

### Task 8: `aw comment` và quyết `CMT-n`

**Files:** Create `comments.py`; Modify `cli.py`, `commands.py` (`set_field` cho `Decision`), `review.py` (gói agent rà có `CMT-n` `code` + `fix` chưa thành `FIND`); Test `test_comments.py`, `test_cli.py`.

**Interfaces — Consumes:** `COMMENTS`, `HUMAN_FIELDS` (Task 3); `save_files`; `scan_secrets`; `loop.add_reopen`.
**Interfaces — Produces:**
- `COMMENT_LIMIT = 20000`.
- `comments.add(console: Console, work: WorkDir, path: Optional[Path]) -> str`: người, terminal thật. Đọc file hay `console` tới hết; chuẩn hoá (SP3a §5.2), bỏ ký tự điều khiển trừ `\n`, `\t`; rỗng → `Refused`; dài quá → `Refused`; có secret → `Refused` chỉ nêu loại và số dòng. Cấp `CMT-n`, ghi mục với nguyên văn trong `>`, bốn trường `unknown`, commit `aw: góp ý CMT-n`.
- `comments.undecided(ctx) -> List[str]`: `CMT-n` có `Decision` `none`, hay `Proposed` còn `unknown`.
- `comments.open_fixes(ctx) -> List[str]`: `CMT-n` quyết `fix` mà đường đi chưa xong: `code` — chưa có `FIND` nào ghi `CMT-n` ở `Requirement` hay tiêu đề trong báo cáo đã duyệt mới nhất; `requirement` — chưa có nguồn `Kind: person` trỏ `CMT-n` trong `work-item` đã duyệt.
- `comments.unreplied(ctx) -> List[str]`: `reply` mà `Reply` trống.
- Khi người đặt `Decision: fix`, cùng commit: `Reopen("verify" | "plan", "CMT-n", …, "machine")`.
- Gói agent: có `CMT` `Proposed: unknown` → agent điền rồi `aw save comments.md`; có `reply` trống → agent soạn `Reply`.
- CLI: `aw comment [<file>]` (người).

- [ ] **Step 1: Test** — `test_comment_from_file_gets_cmt_1`; `test_comment_crlf_bom_normalised`; `test_comment_empty_refused`; `test_comment_too_long_refused`; `test_comment_with_secret_refused_and_not_echoed`; `test_comment_needs_terminal`; `test_agent_fills_fields`; `test_fix_code_reopens_verify`; `test_fix_requirement_reopens_plan`; `test_reply_asks_agent_for_reply`; `test_undecided_lists_new_comment`; `test_open_fix_until_find_names_cmt`.
- [ ] **Step 2:** → FAIL. **Step 3:** Hiện thực. **Step 4:** `pytest`, `mypy` → đạt.
- [ ] **Step 5:** Commit `feat(aw): aw comment và quyết góp ý (SP4c2 Task 8)`, push.

### Task 9: Stage `deploy`

**Files:** Create `checks/deploy.py`; Modify `checks/registry.py` (`IMPLEMENTED` thêm `deploy`; bỏ `Pending` của `CAP-deploy-01…04`), `loop.py` (`_deploy_gate`, khung `delivery.md`), `commands.py` (`confirm rollback`), `packages.py` (gói người: phần `Release`, `## Rollback`; gói agent), `cli.py`; Test `test_checks_deploy.py`, `test_loop_deploy.py`.

**Interfaces — Consumes:** `target.refresh`, `target.behind` (Task 4); `merged.find`, `merged.differing` (Task 6); `records.write`, `records.pushed` (Task 7); `comments.undecided`, `comments.open_fixes`, `comments.unreplied` (Task 8); `review.approved`, `review.doc`; `registry.run("verify", …)`.
**Interfaces — Produces:**
- `deploy.gate_problems(ctx) -> List[Finding]` (`CAP-deploy-01`): theo thứ tự spec §5.2.1 bước 4 — phiên bản ở `HEAD` khác `Change version` của báo cáo đã duyệt; dấu báo cáo hết hiệu lực; checker `verify` (PRE, POST) có lỗi; `behind`; `undecided`, `open_fixes`, `unreplied`; `Release` `none`; `Release: yes` (mã `deploy:release-later`, chữ “chưa làm, thuộc SP6”); dấu `confirm rollback` không khớp.
- `deploy.rollback_digest(ctx) -> str`: dấu vân của `Release` và `## Rollback` (SP3a §5.7).
- `commands.confirm(…, "rollback")`: người; in `Release` và `## Rollback`; đòi `Release` đã đặt; ghi dấu `confirm`, `target="delivery:rollback"`.
- `_deploy_gate(run, ctx) -> Tuple[Optional[Step], Context]`:
  1. chưa có `delivery-result.md` trên `aw-records` cho việc: khung `delivery.md` nếu chưa có; `## Rollback` trống → bước `work` cho agent; `Release` chưa đặt hay chưa xác nhận → bước `human` (“`aw set head Release "no: <lý do>"`, rồi `aw confirm rollback`”);
  2. `gate_problems` có lỗi → bước nói việc kế (`aw reopen verify`, `aw sync`, `aw set CMT-n Decision …`), không bảo merge;
  3. cổng đạt: `act` → `refresh`, `merged.find(tip=đầu nhánh đích, base=Base, reviewed=commit của lượt, version=Change version)`; chưa thấy → bước `human` “merge bằng cách của bạn, push, rồi nhắn tiếp”, kèm file lệch và thời điểm fetch cuối;
  4. thấy: `records.write` `delivery-result.md` (`Merged by` từ dấu `confirm rollback`, `Commit author` từ `Merge.author`, `Mismatch` khi có); đẩy hỏng → bước `human` nêu lý do, lần sau thử lại;
  5. `Mismatch` → bước `human` “phiên bản đã merge khác phiên bản đã rà; mở việc mới: `aw start …`”, stage không xong;
  6. không thì None: `deploy` xong; `next` báo “việc xong (không phát hành)”.
- `registry`: `CAP-deploy-01` PRE = `gate_problems`; `CAP-deploy-03` POST = dấu `confirm rollback` khớp; `CAP-deploy-04` POST = `records.pushed` và không `Mismatch`; `CAP-deploy-02` vẫn của người, ghi chú “hook ở SP5”.
- Khi mọi stage tới `deploy` xong, `next` nói “việc xong; `operate` thuộc SP4d” thay vì ném lỗi.

- [ ] **Step 1: Test** — `test_delivery_frame_written`; `test_waits_for_release_and_confirm`; `test_release_yes_stops_before_merge_says_sp6`; `test_rollback_changed_after_confirm_asks_again`; `test_gate_version_changed_after_review_asks_verify`; `test_gate_target_moved_asks_sync`; `test_gate_undecided_comment_blocks`; `test_comment_after_confirm_blocks`; `test_waits_for_merge_with_last_fetch`; `test_fast_forward_merge_finishes_work`; `test_merged_by_is_confirmer_not_commit_author`; `test_push_failure_retried_next_time`; `test_mismatch_not_done_suggests_new_work`; `test_agent_never_told_to_merge` (không bước `work` nào chứa `git merge`).
- [ ] **Step 2:** → FAIL. **Step 3:** Hiện thực. **Step 4:** `pytest`, `mypy` → đạt.
- [ ] **Step 5:** Commit `feat(aw): stage deploy không phát hành (SP4c2 Task 9)`, push.

### Task 10: `aw import`, `aw start --from`

**Files:** Create `importing.py`; Modify `work.py` (`start`), `cli.py`, `packages.py` (gói agent chỉ tới `imports/<artifact>.md`); Test `test_importing.py`, `test_work.py`, `test_cli.py`.

**Interfaces — Consumes:** `scan_secrets`; `save_files`; `loop.current_stage`, `loop.stage_of`; `work.target_refs`.
**Interfaces — Produces:**
- `IMPORTABLE = ("requirements", "design", "task-plan")`; `IMPORT_LIMIT = 1_000_000`.
- `importing.add(console, work, artifact: str, path: Path) -> str`: người, terminal thật. Từ chối với lý do riêng cho `work-item`, `change`, `review-report`, `delivery`, `evidence`, `approvals`, `state`, tên khác; artifact đã có file lưu khác khung; stage của nó đã xong; file không đọc được dạng UTF-8; quá `IMPORT_LIMIT`; có secret. Đạt → chép (đã chuẩn hoá) vào `imports/<artifact>.md`, commit.
- Gói agent của stage có `imports/<artifact>.md` thêm dòng “chuyển `imports/<artifact>.md` vào khuôn rồi `aw save`”.
- `work.start(git, name, target, from_branch: Optional[str] = None)`: có `from_branch` → nhánh `aw/<tên>` tạo tại đầu `refs/heads/<from_branch>` (hay `origin/`); `proposed_base` = `git merge-base <from> <đích>`. CLI `aw start <tên> --target <nhánh> [--from <nhánh>]`.

- [ ] **Step 1: Test** — `test_import_requirements_lands_in_imports`; `test_import_review_report_refused`; `test_import_change_points_to_start_from`; `test_import_existing_artifact_refused`; `test_import_done_stage_refused`; `test_import_secret_refused`; `test_import_not_utf8_refused`; `test_agent_package_points_to_import`; `test_start_from_branch_base_is_fork_point`; `test_start_from_missing_branch_refused`.
- [ ] **Step 2:** → FAIL. **Step 3:** Hiện thực. **Step 4:** `pytest`, `mypy` → đạt.
- [ ] **Step 5:** Commit `feat(aw): aw import và start --from (SP4c2 Task 10)`, push.

### Task 11: Đầu cuối, rà cả nhánh, repo thật

**Files:** Modify `test_e2e.py`, `e2e_driver.py` (repo mẫu có `origin` trần); `PROGRESS.md`; `docs/decisions.md`.

- [ ] **Step 1:** Sáu kịch bản đầu cuối của spec §5.8 với bản `.pyz`: (1) không phát hành, fast-forward, việc xong và `aw-records` có trên `origin`; (2) squash rồi sửa tiếp cùng file; (3) nhánh đích đi tiếp trước khi rà → `sync` không xung đột, `sync` xung đột có khai, xung đột không khai bị từ chối; (4) `comment` có secret, `comment` thường, `fix` `code` mở lại `verify`, góp ý sau `confirm rollback` chặn; (5) `import requirements`, `import review-report` bị từ chối; (6) `start --from`.
- [ ] **Step 2:** Chạy: `AW_PYZ=dist/aw.pyz .venv/bin/pytest tests/engine/test_e2e.py` → đạt; push, CI (Ubuntu, 3.x) xanh.
- [ ] **Step 3:** Một agent mới (model mạnh nhất có được) rà cả nhánh từ commit đầu của Task 1 tới đầu; sửa theo lượt rà, mỗi lỗi có test đỏ rồi xanh; ghi mục `D-` vào `docs/decisions.md` như D-111.
- [ ] **Step 4:** Người thử trên repo thật có `origin`: `sync`, `comment`, một lần merge thật. Ghi kết quả vào mục dưới.
- [ ] **Step 5:** Commit `test(aw): đầu cuối của deploy, sync, comment, import (SP4c2 Task 11)`, push.

## Kết quả thử repo thật

(chưa chạy)

### Lần thử 2026-12-13 (repo 1 `aw-trail`, D-148; duyệt do agent gõ theo D-149/D-150)
`delivery` "không phát hành" (repo thử không có hệ thống triển khai ngoài; SP6 chưa nối): người `aw set head Release "no: …"` rồi `aw confirm rollback` (PTY) — cổng hoạt động đúng, merge bị chặn cho tới khi xác nhận. Merge thật fast-forward `81b496a..20773a3` lên `origin/trial-target` (nhánh đích phải có trên origin trước — lần đầu `aw next` báo fetch lỗi vì chỉ có nhánh cục bộ); sau merge việc `done`, `aw-records` có trên origin. Chưa thử (tuỳ chọn, không còn là điều kiện theo D-148): `sync` có/không xung đột, `comment`, `import`, `start --from`.
