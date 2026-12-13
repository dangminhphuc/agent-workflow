# SP4c1 — `verify`: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `aw.pyz` đi từ `implement` xong tới báo cáo rà được người duyệt. Báo cáo `merge` → `next` nói `deploy` thuộc SP4c2. Báo cáo `do-not-merge` → sửa rồi rà lượt 2.

**Architecture:** Mỗi việc một module nhỏ: lượt rà (`aw.review`), agent rà (`aw.reviewer`), lệnh máy chạy (`aw.machine_runs`), kết luận được giữ (`aw.keep`). Checker ở `aw.checks.verify`. `aw.loop` thêm một cổng cho `verify`, giống cổng của `implement`.

**Tech Stack:** Python ≥ 3.9, chỉ thư viện chuẩn; `git`; pytest, mypy `--strict`.

**Spec:** `docs/specs/SP4c1-verify.md` (D-108). Luật: `interface/stages/05-verify.md`, `interface/invariants.md`. Dữ liệu: `docs/specs/SP3a-data.md` §5.4–5.7.

## Global Constraints

- Như Global Constraints của `docs/plans/SP4b2-implement.md`.
- Code trước lần thử repo thật của SP4b1, SP4b2 (D-110).
- `VERIFY_TIMEOUT = 3600` giây cho lệnh rà, e2e, đo, quét động.
- Con trỏ `code:`, `test:`, `doc:` trong báo cáo giải ở commit được rà; chỗ khác giữ như cũ.
- Báo cáo, kết quả máy, thông báo đều qua quét secret; không in giá trị secret.
- Mỗi task xong: `.venv/bin/pytest tests && .venv/bin/mypy` sạch, commit, sửa `PROGRESS.md`, push `v2`.

## Review Focus

1. Lệnh rà sửa mã rồi trả kết quả đạt — kết quả bị bỏ, mã không bị engine xoá (Task 4).
2. Mở lượt 2 làm `breakdown` tưởng input đã đổi — không được quay vòng (Task 3).
3. Lệnh rà, e2e hay đo treo, in JSON hỏng hoặc in secret — bước rõ lý do, không lưu secret (Task 4, 5, 6).
4. Người chọn `fix`, chấp nhận hay đọc mã nhạy cảm, rồi duyệt — dấu duyệt là của bản cuối, không tự mất hiệu lực (Task 8).
5. Số đo là `NaN`, vô cực, chữ, `true`, hay trùng metric — không đạt, không ném lỗi (Task 6).

## Chỗ plan tự đặt thêm (người xem khi duyệt plan)

1. Agent rà trả nguyên chữ báo cáo Markdown trong JSON, để dùng lại bộ đọc khuôn có sẵn.
2. Khi đếm input cũ hay mới, `breakdown` chỉ nhìn báo cáo **đã duyệt** gần nhất có phát hiện cần sửa. Không vậy thì mở lượt 2 lại đẩy việc về `breakdown`.
3. Kết quả máy ghi vào báo cáo trước khi người xem. Sau đó agent rà không sửa được phần này.
4. Phiên mở tay chạy `aw save review/<n>.md`; phán của agent nằm ở file `.aw/judge/<việc>/verify-review.result.json`. Phải lưu cả hai.
5. Agent rà giải thích được vì sao một câu hỏi đang chờ bằng `pending` ở `Verdicts`; không thêm trường mới.

## File Structure

```
src/aw/formats/review.py    khuôn review/<n>.md
src/aw/review.py            lượt rà: mở, đọc, phát hiện cần sửa, phát hiện máy
src/aw/reviewer.py          gói rà, chạy lệnh Review, nhận kết quả mở tay
src/aw/machine_runs.py      e2e, đo, quét động; ghi Machine results
src/aw/sarif.py             đọc SARIF, so hai bên
src/aw/measure.py           đọc số đo, Target
src/aw/keep.py              danh sách được giữ, kiểm dòng giữ
src/aw/checks/verify.py     CAP-verify-*, INV-002, 005, 007, 018
sửa: formats/__init__.py, formats/requirements.py, store.py, checks/__init__.py, checks/registry.py,
     checks/breakdown.py, checks/implement.py, checks/invariants.py, pointers.py, evidence.py, exceptions.py,
     judge.py, loop.py, commands.py, packages.py, runner.py, cli.py
tests/engine/: một file test cho mỗi module mới, verify_data.py, fake_reviewer.py; mở rộng test có sẵn và test_e2e.py
```

---

### Task 1: Khuôn báo cáo, phiên bản báo cáo, nhãn lát

**Files:** Create `formats/review.py`; Modify `formats/__init__.py`, `formats/requirements.py`, `store.py`, `checks/registry.py`, `cli.py`, `pointers.py`, `checks/breakdown.py` (chữ báo); Test `test_formats.py`, `test_store.py`, `test_registry.py`, `test_cli.py`.

**Interfaces — Produces:**
- `REVIEW: FileSpec` (`kind="review-report"`, `title="Review <n>"`), theo spec SP3a §5.4:
  - head: `Change version`, `Base`, `Merge verdict` (`merge`, `do-not-merge`);
  - mục `FIND-n`: `Level` (`block`, `should-fix`), `Location`, `Requirement`, `By` (`agent`, `machine`), `Items`, `Choice`† (`fix`, `skip`; mặc định `none`); tiêu đề bắt buộc;
  - mục `EXC-n`: `Item`, `Reason`;
  - bảng: `Verdicts` (`Requirement`, `Verdict`, `Pointers`, `Questions`, `Kept from`), `Security points` (`Kind`, `Pointers`, `Kept from`), `Security catalogue` (`Category`, `Result`, `Pointers or reason`, `Kept from`), `Behaviour changes` (`Change`, `Pointers`, `Kept from`), `Machine results` (`Kind`, `Result`, `Detail`), `Sensitive code readers` (`Name`, `Kept from`), `Acceptance` (`Name`, `Words`, `Kept from`), `Not kept` (`Conclusion`, `Round`, `Reason`);
  - `Performance impact`: văn tự do, không bắt buộc.
- `spec_for("review/<n>.md") -> REVIEW`, `n` ≥ 1, không số 0 đầu. `artifact_of` trả `review-report`; `_version` và `_parts` chỉ lấy file số lớn nhất.
- `REQ` thêm `FieldSpec("Target", required=False)`.
- `store._check_machine` chặn cả `FIND` có `By: machine`, bảng `Machine results`, `Sensitive code readers`, `Acceptance`: đường lưu của agent phải giữ nguyên.
- Bộ đếm `FIND` và `EXC` dùng chung mọi lượt: mã cũ chép lại được, mã mới không dùng lại số cũ.
- Nhãn: `verify` và mã của nó → `SP4c1`; `deploy`, `sync`, `comment`, `import`, `CMT` → `SP4c2`; `operate`, `OPS` → `SP4d`.

- [ ] **Step 1: Test** — `test_review_format_round_trips`; `test_review_version_is_highest_number` (có `2.md` và `10.md` → lấy `10.md`); `test_review_name_refuses_leading_zero`; `test_agent_cannot_edit_machine_finding`; `test_agent_cannot_edit_machine_results`; `test_agent_cannot_write_acceptance`; `test_find_ids_unique_over_rounds`; `test_later_labels` (`deploy` → `SP4c2`, `operate` → `SP4d`).
- [ ] **Step 2:** chạy các test trên → FAIL. **Step 3:** Hiện thực. **Step 4:** `pytest`, `mypy` → đạt.
- [ ] **Step 5:** Commit `feat(aw): khuôn báo cáo rà (SP4c1 Task 1)`, push.

### Task 2: Đọc ở commit được rà, con trỏ `FIND`

**Files:** Modify `checks/__init__.py`, `pointers.py`; Test `test_pointers.py`.

**Interfaces — Produces:**
- `Context.at(commit: str) -> Context`: bản sao mà `code:`, `test:`, `doc:` đọc ở `commit`; `base` và `declaration` không đổi.
- `pointers.resolve(ref, ctx)` giữ chữ ký cũ; dùng commit của `at` khi có.
- `FIND-n` giải được khi có ở bất kỳ `review/<n>.md` nào; `EXC-n` ở `security.json` hay báo cáo.

- [ ] **Step 1: Test** — `test_code_pointer_at_change` (file mới: hỏng ở điểm xuất phát, giải được qua `ctx.at(head)`); `test_at_keeps_declaration_of_base`; `test_find_in_old_round_resolves`; `test_find_missing_does_not_resolve`.
- [ ] **Step 2:** → FAIL. **Step 3:** Hiện thực. **Step 4:** `pytest`, `mypy` → đạt.
- [ ] **Step 5:** Commit `feat(aw): con trỏ ở phiên bản được rà (SP4c1 Task 2)`, push.

### Task 3: Lượt rà, phát hiện máy, đường quay lại `breakdown`

**Files:** Create `review.py`; Modify `checks/breakdown.py`, `loop.py` (`input_versions`, `work_reasons`), `evidence.py` (`_FILES` thêm `review`, `performance`); Test `test_review.py`, `test_checks_breakdown.py`, `test_loop_breakdown.py`.

**Interfaces — Produces:**
- `review.numbers(ctx) -> List[int]`; `review.current(ctx) -> Optional[int]`; `review.doc(ctx, n) -> Optional[Doc]`; `review.path(n) -> str`.
- `review.approved(ctx) -> Optional[int]`: lượt mới nhất có dấu `approve` khớp.
- `review.needed(ctx) -> bool`: chưa có lượt, hay phiên bản thay đổi / artifact đầu vào khác lượt hiện tại ghi ở `evidence/review.json`. `open-questions` cũng là đầu vào: câu trả lời mới thì mở lượt mới.
- `review.open(ctx) -> int`: ghi dòng lượt ở `evidence/review.json` (trường theo SP3a §5.5), rồi ghi khung `review/<n>.md` trong cùng một commit. Khung chứa thứ spec §5.3 liệt kê; phần được giữ để trống tới Task 7.
- `review.to_fix(ctx) -> List[str]`: ở lượt **đã duyệt gần nhất**: `FIND` mức `block`, và `should-fix` có `Choice: fix`.
- `review.unplanned(ctx) -> List[str]`: phần của `to_fix` chưa có task `Fixes`.
- `review.machine_findings(ctx) -> List[MachineFinding]`; `MachineFinding(title: str, location: str, items: Tuple[str, ...])`: phát hiện quét và luật không chặn, không bị tắt; task khai rộng. Tỉ lệ = số file khớp ở điểm xuất phát / số file trong đó đã đổi; khớp 0 → bỏ; đổi 0 → vượt; task có lý do đã xác nhận → bỏ; so `>` với `Over-declare ratio`.
- `inv_003`: `Fixes` phải là danh sách `FIND-n` có thật; mỗi mã ở `to_fix` có task. Task chỉ `Fixes` không cần `Serves`.
- `input_versions(ctx, "breakdown")`: `review-report` = phiên bản của lượt đã duyệt gần nhất có `to_fix` khác rỗng; không có thì bỏ khoá này. INV-005 ở `verify` bỏ qua `open-questions` và `review-report`.

- [ ] **Step 1: Test** — `test_open_round_lists_every_requirement`; `test_old_unfixed_find_copied_with_choice`; `test_machine_finding_for_old_secret_not_blocking`; `test_blocking_item_never_machine_finding`; `test_wide_task_ratio` (300 khớp, 2 đổi, ngưỡng 10 → có; 20 khớp, 2 đổi → không); `test_confirmed_wide_task_is_skipped`; `test_inv_003_needs_task_for_block`; `test_inv_003_skip_needs_no_task`; `test_opening_round_two_keeps_breakdown_done`; `test_answered_question_opens_new_round`.
- [ ] **Step 2:** → FAIL. **Step 3:** Hiện thực. **Step 4:** `pytest`, `mypy` → đạt.
- [ ] **Step 5:** Commit `feat(aw): lượt rà và phát hiện máy (SP4c1 Task 3)`, push.

### Task 4: Agent rà

**Files:** Create `reviewer.py`, `tests/engine/fake_reviewer.py`; Modify `judge.py`, `packages.py`, `commands.py`; Test `test_reviewer.py`, `test_judge.py`.

**Interfaces — Consumes:** `review.*`, `judge.execute`. **Produces:**
- `judge.execute(..., limit: int = OUTPUT_LIMIT)`; gói rà dùng `reviewer.OUTPUT_LIMIT = 4 << 20` byte.
- `reviewer.capabilities(ctx) -> Tuple[str, ...]`: luôn `CAP-verify-01`, `03`, `09`; `10` khi `high`; `11` khi `bugfix`/`chore`; `12` khi thay đổi đụng `Production code`; `19` khi lời chấp nhận của lượt trước thuộc danh sách được giữ.
- `reviewer.package(ctx, n: int, errors: Sequence[str]) -> str`: thứ spec §5.4 liệt kê, khung, lỗi cần sửa.
- Kết quả: JSON đúng khoá `{"format": 1, "report": "<Markdown>", "capabilities": [...], "findings": []}`; hình `capabilities` như `judge._checked`.
- `reviewer.run(ctx, n: int, errors: Sequence[str]) -> Outcome` (`judge.Outcome`): so `HEAD`, chỉ mục git và `git.dirty()` kèm nội dung file trước/sau; khác → `Refused("agent rà đã sửa cây việc: <file>")`, không lưu gì, không hoàn tác gì. Đạt → lưu báo cáo và `judgements/verify-<n>.json` trong một commit, `by: "command"`.
- `reviewer.accept_manual(ctx, file: Path) -> str`: chỉ khi engine đã phát bước `session` cho đúng lượt và đúng phiên bản; lưu như trên, `by: "manual"`. Lượt đã có kết quả bằng lệnh → từ chối.
- `reviewer.done(ctx, n: int) -> bool`: báo cáo và phán cùng ghi một phiên bản báo cáo. Trường người ghi và `Machine results` không tính vào phiên bản này (`reviewer.report_digest(doc) -> str`).
- `CAP-verify-09` khi có tài liệu liên quan: mỗi tài liệu cần một `doc:` và một `code:` vào file đã đổi trong phạm vi của nó.

- [ ] **Step 1: Test** — `test_command_review_saves_report_and_verdicts_together`; `test_review_that_edits_code_is_dropped` (file sửa vẫn còn, không có báo cáo mới); `test_review_that_commits_is_dropped`; `test_no_command_asks_session`; `test_manual_refused_without_session`; `test_manual_refused_after_command`; `test_bad_json_asks_session`; `test_review_timeout`; `test_secret_in_report_refused_and_not_shown`; `test_capabilities_by_job_and_risk`; `test_person_field_keeps_verdicts_current`; `test_09_needs_pointer_per_document`.
- [ ] **Step 2:** → FAIL. **Step 3:** Hiện thực. **Step 4:** `pytest`, `mypy` → đạt.
- [ ] **Step 5:** Commit `feat(aw): agent rà (SP4c1 Task 4)`, push.

### Task 5: e2e và quét động

**Files:** Create `sarif.py`, `machine_runs.py`; Modify `runner.py`, `evidence.py`; Test `test_sarif.py`, `test_machine_runs.py`.

**Interfaces — Produces:**
- `runner.Ran` thêm `report: Optional[bytes] = None` (không ghi ra JSON; tối đa 16 MiB, quá → `problem`). `performance` và `dast` bắt buộc có báo cáo. `e2e` khai `Report` thì đọc JUnit.
- `sarif.Result(rule: str, location: Optional[str], message: str, level: str)`; `sarif.read(raw: bytes) -> Tuple[List[Result], str]` (kết quả, phiên bản bộ quét); `sarif.SarifError`.
- Mức: `security-severity` ≥ 9 `critical`, ≥ 7 `high`, ≥ 4 `medium`, còn lại `low`; thiếu thì `error` = `high`, `warning` = `medium`, khác = `low`.
- `sarif.new(base: Optional[Tuple[List[Result], str]], change: Tuple[List[Result], str]) -> List[Result]`: khớp `(rule, location)`; không vị trí thì `(rule, message)`; `base` None hay khác phiên bản → mọi kết quả.
- `machine_runs.key(ctx) -> str`: phiên bản thay đổi, digest lời khai, phiên bản engine, số lượt.
- `machine_runs.ensure(ctx, n: int) -> None`: chạy e2e, đo (Task 6), quét động (chỉ `high`); lưu ở `evidence/review.json["rounds"][n]["machine"]`, rồi ghi bảng `Machine results`. Đã có cùng `key` thì không chạy lại.
- `machine_runs.ready(ctx, n) -> bool`; `machine_runs.blocking(ctx, n) -> Dict[str, str]`: mã → lý do. Mã: `e2e:<số dòng lệnh>`, `measure:REQ-n`, `dast:<luật>:<vị trí>`, `dast:not-run`.
- Quét động ở điểm xuất phát dùng `basetree.checkout`; mọi lệnh có `VERIFY_TIMEOUT`.
- Lệnh làm đổi file git theo dõi → kết quả đó không đạt và nêu file.

- [ ] **Step 1: Test** — `test_e2e_zero_tests_blocks`; `test_e2e_without_report_uses_exit_code`; `test_no_e2e_command_blocks`; `test_same_key_runs_once`; `test_new_round_runs_again`; `test_dast_only_for_high`; `test_dast_old_result_not_blocking`; `test_dast_new_high_blocks`; `test_dast_version_differs_all_new`; `test_dast_base_fails_all_new`; `test_dast_change_fails_is_not_run`; `test_sarif_levels` (điểm `7.0` → `high`; `error` không điểm → `high`); `test_bad_sarif_is_not_run`; `test_command_editing_code_blocks`.
- [ ] **Step 2:** → FAIL. **Step 3:** Hiện thực. **Step 4:** `pytest`, `mypy` → đạt.
- [ ] **Step 5:** Commit `feat(aw): e2e và quét động (SP4c1 Task 5)`, push.

### Task 6: Mục tiêu, số đo, `INV-011`

**Files:** Create `measure.py`; Modify `machine_runs.py`, `evidence.py`, `checks/implement.py`, `checks/require.py`, `checks/registry.py`, `loop.py`; Test `test_measure.py`, `test_checks_implement.py`, `test_loop_implement.py`.

**Interfaces — Produces:**
- `measure.Target(metric: str, op: str, value: Decimal, unit: str)`; `measure.target(text: str) -> Optional[Target]` đọc `<metric> <= <số> <đơn vị>` hay `>=`; metric và đơn vị không có dấu cách; số hữu hạn.
- `measure.read(raw: bytes) -> Dict[str, Tuple[Decimal, str]]`; `measure.MeasureError` khi sai hình, trùng metric, `NaN`, vô cực, `true`, chữ.
- `measure.met(target, found) -> bool`: cùng metric, cùng đơn vị, so đúng dấu.
- `require`: `Target` sai khuôn → lỗi; `Kind: performance` mà thiếu `Target` → lỗi (mã `INV-009`, cảnh báo từ `require`, chặn ở `implement`).
- `evidence.run_performance(ctx) -> None`: việc `perf`; chạy mọi dòng `performance` của `implement` ở hai cây; ghi `performance.json` gồm `base`, `change`, `change_version`, `key`.
- `implement.inv_011(ctx)`: thiếu một bên, hỏng, khác tập metric hay đơn vị, cũ → lỗi. `Base: none` → lỗi nói rõ. Không xét đạt mục tiêu.
- `verify`: có `Target` thì chạy dòng `performance` của `verify`; hai dòng trả cùng metric → lỗi.

- [ ] **Step 1: Test** — `test_target_parses` (`login_ms <= 1000 ms`); `test_target_refuses_unknown_op`; `test_read_refuses_bad_numbers` (`NaN`, `Infinity`, `true`, `"5"`, trùng tên); `test_unit_must_match`; `test_equal_meets_target`; `test_inv_011_needs_both_sides`; `test_inv_011_same_metrics`; `test_perf_base_none_blocks`; `test_verify_measures_when_target`; `test_verify_missing_metric_blocks`; `test_performance_requirement_needs_target`.
- [ ] **Step 2:** → FAIL. **Step 3:** Hiện thực. **Step 4:** `pytest`, `mypy` → đạt.
- [ ] **Step 5:** Commit `feat(aw): mục tiêu và số đo (SP4c1 Task 6)`, push.

### Task 7: Giữ kết luận

**Files:** Create `keep.py`; Modify `review.py`, `store.py`, `reviewer.py`; Test `test_keep.py`.

**Interfaces — Produces:**
- `keep.Kept(section: str, key: str, round: int, row: Tuple[str, ...])`; `keep.candidates(ctx) -> List[Kept]` theo `CAP-verify-18` và spec §5.7. Nguồn là lượt đã duyệt gần nhất; `round` là lượt làm ra kết luận đầu tiên.
- So file bằng mã blob giữa commit của **lượt gốc** và commit hiện tại. Commit không còn đọc được → không giữ.
- `met` giữ khi: khúc `REQ` giống; mọi file của con trỏ giống; mọi file khớp `Code` của task phục vụ `REQ`, hay task `Fixes` một `FIND` nêu `REQ`, giống nhau (kể cả file thêm, xoá).
- Con trỏ tới artifact: khúc của mục phải giống; `artifact:<tên>` thì cả artifact phải giống.
- Không giữ: phán khác `met`, dòng không con trỏ, kết quả máy. Dòng `không áp dụng` của danh mục bảo mật cũng xét lại.
- Người đọc mã nhạy cảm: giữ khi mọi file nhạy cảm bị đụng giống; lời chấp nhận: giữ khi không `REQ` nào đổi.
- Phán `agent`: `kept_from` do máy ghi; phán giữ được thì không hỏi lại, trừ phần tài liệu đổi của `CAP-verify-09`.
- `review.open` điền các dòng này, lưu danh sách ở `evidence/review.json`.
- `keep.check(doc: Doc, wanted: Sequence[Kept]) -> List[Problem]`: mỗi mục hoặc có dòng giống hệt gốc trừ `Kept from`, hoặc ở `Not kept` kèm lý do; dòng giữ ngoài danh sách → lỗi. `store` gọi khi lưu báo cáo.
- Lời chấp nhận trong khung không có hiệu lực tới khi `CAP-verify-19` được phán `pass`; phán `fail` thì engine bỏ dòng đó và lượt này cần lời chấp nhận mới.

- [ ] **Step 1: Test** — `test_met_kept_when_files_same`; `test_met_not_kept_when_pointed_file_changes`; `test_met_not_kept_when_new_file_matches_task_code`; `test_requirement_change_drops_met`; `test_partial_never_kept`; `test_kept_twice_names_first_round`; `test_superseded_verdict_not_revived`; `test_added_kept_row_refused`; `test_dropped_row_needs_reason`; `test_machine_results_never_kept`; `test_missing_commit_keeps_nothing`; `test_acceptance_dropped_when_19_fails`; `test_sensitive_reader_dropped_when_file_changes`; `test_not_applicable_row_reconsidered`.
- [ ] **Step 2:** → FAIL. **Step 3:** Hiện thực. **Step 4:** `pytest`, `mypy` → đạt.
- [ ] **Step 5:** Commit `feat(aw): giữ kết luận giữa các lượt rà (SP4c1 Task 7)`, push.

### Task 8: Lệnh của người, ngoại lệ ở `verify`

**Files:** Modify `commands.py`, `cli.py`, `exceptions.py`, `packages.py`; Test `test_cli.py`, `test_exceptions.py`, `test_packages.py`, `test_review.py`.

**Interfaces — Produces:**
- `aw set FIND-n fix|skip`: chỉ phát hiện `should-fix` của lượt hiện tại; dấu phủ mục trừ `Choice`.
- `commands.accept(console, work) -> str` (`aw accept`): hỏi tên, lời chấp nhận nhiều dòng; hiện các yêu cầu; gõ `yes`. Dấu `set`, target `acceptance:<n>`, phủ phiên bản thay đổi và `requirements`.
- `commands.read_sensitive(console, work) -> str` (`aw read-sensitive`): hiện diff đủ của file nhạy cảm bị đụng; hỏi tên; gõ `yes`. Dấu target `sensitive:<n>`, phủ phiên bản thay đổi. Không có file nào → từ chối.
- Cả hai từ chối tên, lời rỗng, secret, và báo cáo không phải `merge`; ghi cả tên người được ghi lẫn người ghi (git).
- `exceptions.add` ở `verify`: chặn, bảo ghi `EXC-n` trong báo cáo. `confirm`, `reject`, `status`, `pending` đọc cả hai nơi; mục ở `verify` chỉ nhận `dast:…` và `notes:<phụ thuộc>`.
- Nội dung dấu: `dast` phủ dòng mã tại vị trí (URL thì phủ kết quả SARIF cộng phiên bản thay đổi); `dast:not-run` phủ lý do hỏng cộng phiên bản thay đổi; `notes` phủ tên và hai phiên bản.
- `review.people(ctx, n) -> List[str]`: việc người còn phải làm, theo spec §5.8, chưa gồm duyệt.
- `aw approve review-report`: từ chối khi `people` khác rỗng hay còn lỗi máy; là dấu cuối. `reject review-report` như artifact khác; dấu từ chối phần bị đụng lưu target của phần đó.
- `aw approve touched` ở `verify` thêm lựa chọn `no` kèm lý do → dấu `reject`.
- `packages.human(ctx, "verify")`: đúng thứ tự spec §5.8; kết quả mở tay có cảnh báo.

- [ ] **Step 1: Test** — `test_choice_only_should_fix`; `test_accept_needs_terminal_and_name`; `test_accept_refused_for_do_not_merge`; `test_acceptance_lost_when_requirements_change`; `test_read_sensitive_shows_full_diff`; `test_approve_report_refused_until_people_done`; `test_approval_survives_next` (duyệt rồi gọi `next` hai lần → vẫn hiệu lực); `test_choice_after_approval_needs_new_approval`; `test_verify_exception_refuses_other_items`; `test_dast_exception_lost_when_code_changes`; `test_notes_exception_covers_both_versions`; `test_touched_part_can_be_rejected`; `test_manual_review_warned`.
- [ ] **Step 2:** → FAIL. **Step 3:** Hiện thực. **Step 4:** `pytest`, `mypy` → đạt.
- [ ] **Step 5:** Commit `feat(aw): lệnh của người ở verify (SP4c1 Task 8)`, push.

### Task 9: Checker của `verify`

**Files:** Create `checks/verify.py`, `tests/engine/verify_data.py`; Modify `checks/registry.py`, `checks/breakdown.py` (`inv_005`), `checks/implement.py` (`inv_018`), `checks/invariants.py`; Test `test_checks_verify.py`, `test_registry.py`.

**Interfaces — Consumes:** Task 1–8. **Produces** (mỗi hàm `(ctx: Context) -> List[Finding]`):
- `verify_01`: kiểm hình của phán agent: `met` có con trỏ giải được ở commit được rà, và có `test:` đạt ở lượt test cuối hoặc `TSK` có bản ghi tay; `pending` nêu `Q-n` chưa trả lời.
- `verify_02`: đủ trường; phiên bản đúng; `merge` theo bảng spec §5.9; `do-not-merge` có `FIND` `block` hoặc `pending` vì câu đang chờ.
- `verify_04`, `05`, `14`: chỉ khi `merge`; mỗi mã ở `machine_runs.blocking` là lỗi, trừ `dast` có đề nghị `EXC`. `05` gồm `Performance impact` (spec §5.6).
- `verify_12`: danh mục `high` mỗi hạng mục đúng một dòng; có điểm đã xem khi đụng mã production.
- `verify_11`: `bugfix` mỗi dòng hành vi có con trỏ giải được; `chore` mỗi phụ thuộc đổi phiên bản có `src:` ở phán của agent, hay `FIND` `block`, hay `EXC notes:<tên>`.
- `verify_13`: mỗi mục của `review.machine_findings` ở ít nhất một `FIND` máy.
- `verify_17` (post): mỗi `EXC` có lý do và dấu hiệu lực. `verify_18`: `keep.check`.
- `verify_06`, `07`, `08`, `15`, `16` (post, `HUMAN`): dấu còn khớp.
- `inv_002` (post), `inv_007` (pre), `inv_005` mở sang `verify`, `inv_018` (post) chặn khi `merge`.
- Mở `INV-001, 014, 015, 016, 017` sang `verify`. `INV-017`: mã đổi từ lúc mở lượt → lỗi. `INV-001`: `review-report` cũ cần sửa không được bị coi là input chưa duyệt của `breakdown`.
- `registry.IMPLEMENTED` thêm `verify`; không mã `verify` nào còn `Pending`.

- [ ] **Step 1: Test** — mỗi hàm một test đạt và một test hỏng; thêm `test_02_merge_with_block`; `test_02_do_not_merge_without_reason`; `test_02_pending_non_blocking_may_merge`; `test_01_failed_test_is_not_proof`; `test_04_skipped_for_do_not_merge`; `test_05_no_target_needs_reason_and_code`; `test_inv_002_only_for_merge`; `test_inv_018_rejected_part_blocks`; `test_verify_code_edit_breaks_inv_017`; `test_no_pending_in_verify`; `test_checkers_never_raise_on_bad_report`.
- [ ] **Step 2:** → FAIL. **Step 3:** Hiện thực. **Step 4:** `pytest`, `mypy` → đạt.
- [ ] **Step 5:** Commit `feat(aw): checker của verify (SP4c1 Task 9)`, push.

### Task 10: Vòng chạy `verify`

**Files:** Modify `loop.py`, `packages.py`, `cli.py`; Test `test_loop_verify.py`, `test_packages.py`.

**Interfaces — Produces:**
- `loop._verify_gate(run: _Run, ctx: Context) -> Tuple[Optional[Step], Context]`: chín bước theo bảng spec §5.2. `peek` không chạy gì, không ghi gì.
- `fix` của `verify` giao lại agent rà: có lệnh `Review` thì engine chạy lại ngay với lỗi trong gói; mỗi lần `next` một lần chạy, đếm vào `Failure limit`; mở tay thì bước `session`.
- Người từ chối thì lời từ chối vào gói rà. Sau khi agent sửa báo cáo, dấu duyệt cũ mất hiệu lực.
- Bước 8: gọi lại từ `breakdown` nhờ `review.unplanned` (`work_reasons` của `breakdown` nêu từng `FIND`).
- Cần sửa và đã có đủ task mới: chờ tới khi `implement` cho phiên bản khác rồi mở lượt mới. Không có mã nào đổi: bước `fix` nói “phát hiện chưa được sửa”.
- `do-not-merge` chỉ vì câu đang chờ: `human`, nêu `aw answer Q-n`.
- `merge` đã duyệt, `to_fix` rỗng → `NotImplementedStage("deploy", "SP4c2")`.

- [ ] **Step 1: Test** — `test_next_opens_round_and_reviews`; `test_peek_runs_and_writes_nothing`; `test_bad_report_goes_back_to_reviewer`; `test_stuck_after_three_bad_reports`; `test_machine_runs_only_for_merge`; `test_failed_e2e_back_to_reviewer`; `test_do_not_merge_goes_to_breakdown`; `test_choice_fix_on_merge_goes_to_breakdown`; `test_round_two_after_fix`; `test_fix_task_without_code_change`; `test_pending_question_asks_person`; `test_rejected_report_back_to_reviewer`; `test_merge_approved_then_deploy_is_sp4c2`.
- [ ] **Step 2:** → FAIL. **Step 3:** Hiện thực. **Step 4:** `pytest`, `mypy` → đạt.
- [ ] **Step 5:** Commit `feat(aw): vòng chạy verify (SP4c1 Task 10)`, push.

### Task 11: Đầu cuối, rà cả nhánh, repo thật

**Files:** Modify `tests/engine/flow_data.py`, `e2e_driver.py`, `test_e2e.py`; docs.

- [ ] **Step 1:** Repo mẫu thêm lệnh giả: `Review`, `e2e`, `performance`, `dast`. Viết chín kịch bản của spec §5.10, mỗi kịch bản một test `test_e2e_verify_<n>_<tên>` chạy trên `.pyz`.
- [ ] **Step 2:** `.venv/bin/pytest tests/engine/test_e2e.py` → đạt; build hai lần → cùng sha256.
- [ ] **Step 3:** CI (Ubuntu, 3.x) xanh; ghi số lần chạy. (macOS và Windows đã bỏ khỏi CI: D-139, D-144.)
- [ ] **Step 4:** Một reviewer mới rà cả nhánh; sửa lỗi Critical và Important, mỗi lỗi một test.
- [ ] **Step 5 (người):** Repo thật: đi tiếp việc của SP4b2. Agent làm tới khi `next` chờ người; người gõ lệnh của người. Agent không tự đánh dấu đạt. Ghi kết quả bên dưới.
- [ ] **Step 6:** Chỗ spec sai → ghi quyết định, sửa spec; `PROGRESS.md`: SP4c1 xong, tiếp SP4c2. Commit, push.

## Kết quả thử repo thật

**Chưa chạy.** Chờ lần thử SP4b1, SP4b2 và Task 11.

### Lần thử 2026-12-13 (repo 1 `aw-trail`, D-148; duyệt do agent gõ theo D-149/D-150)
3 lượt rà. Lượt 1: máy chạy 6 lệnh e2e hỏng vì `aw next` gọi không có venv trong PATH (python hệ thống không có pytest); thông báo "không ghi báo cáo nào" che nguyên nhân — đúng bug mà việc này sửa; kết quả máy dính vào lượt rà, đường chạy lại duy nhất là người `reject` (đã thử: reject hoạt động sạch, mở lượt mới). Lượt 2 mở rồi chết vì sửa `change.md` sau khi mở lượt (`review.needed` gồm inputs). Lượt 3: e2e 6 lệnh đạt; chấm CAP-verify-01/03/09/11/12; người đặt Choice skip cho 11 FIND (10 của máy ở file có sẵn + 1 của rà: rủi ro ANSI escape trong stderr — nên lọc ký tự điều khiển, để làm ở engine), `aw accept` (cần tên trước lời chấp nhận, kết thúc bằng dòng trống), approve `review-report`. Sau reject không có kết luận nào được "kept" — hợp lý nhưng thông báo khó hiểu. Phát hiện cần sửa ở engine: `open_round` ghi nháp `review/<n>.md` bằng khung, mất nháp soạn dỡ cùng số (dính ở lượt 2 và 3).
