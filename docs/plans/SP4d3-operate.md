# SP4d3 — `operate`: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `aw next` chạy được stage `operate`: `Release: no` xong ngay; bản phát hành đạt thì máy lấy tín hiệu bằng lệnh `signals` của lời khai, agent ghi mục `OPS-n`, người quyết từng mục, và `aw start --ops` mở việc mới từ một mục.

**Architecture:** Bốn mảnh nhỏ theo khuôn đã có. `aw.signals` đọc hợp đồng `aw-signals/1` (như `aw.deps`). `aw.operate` giữ thời gian, khoảng theo dõi và lượt tín hiệu (bằng chứng `evidence/signals.json`). `operational-feedback.md` là một format như `comments.md`, có checker `CAP-operate-01/03` và một lượt chấm agent `CAP-operate-02`. `loop._operate_gate` nối chúng thành bước, theo kiểu `_deploy_gate`.

**Tech Stack:** Python ≥ 3.9, chỉ thư viện chuẩn; `git`; pytest, mypy `--strict`.

**Spec:** `docs/specs/SP4d3-operate.md` (D-136). Khung: `src/aw/deps.py`, `src/aw/formats/comments.py`, `src/aw/checks/deploy.py`, `src/aw/loop.py` (`_deploy_gate`, `_stepped`), `src/aw/evidence.py`, `src/aw/machine_runs.py` (`run_command`), `src/aw/commands.py` (`HUMAN_FIELDS`, `set_field`).

## Global Constraints

- Như Global Constraints của `docs/plans/SP4d1-scan.md`: Python ≥ 3.9, `mypy --strict`, lệnh bằng danh sách tham số, portable Windows, test không đọc git config của người dùng.
- Hợp đồng: `{"format": "aw-signals/1", "signals": [{"id", "kind": "metric|log|alert", "name", "at": "<UTC có Z>", "text", "value"?}]}`; `id` duy nhất trong báo cáo; con trỏ `sig:<lượt>.<id>`.
- `Window` dạng `<n>d` hay `<n>h`, n nguyên dương; hết khoảng = `Released at` + `Window`, hay ngay khi bản phát hành bị hoàn tác.
- Chữ trong tín hiệu giống secret thì từ chối cả báo cáo (INV-015); thông báo không in lại giá trị.
- Đồng hồ qua `aw.operate.now()` để test thay được; test không ngủ thật.
- Mỗi task xong: `.venv/bin/pytest tests --ignore=tests/engine/test_e2e.py && .venv/bin/mypy` sạch, commit kèm dòng `Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>`, sửa `PROGRESS.md` mục Bước tiếp theo, push `v2`.

## Review Focus

1. Lệnh `signals` in không phải JSON, quá lớn, hay có chữ giống secret → dừng và nêu nguyên nhân; **không** bao giờ coi là “không có tín hiệu” (Task 1, 4).
2. Báo cáo hợp lệ nhưng `signals` rỗng suốt khoảng theo dõi → stage không xong, nói “hệ thống giám sát chưa báo tín hiệu nào” (Task 4, 6).
3. `Window` hỏng (`0d`, `-1d`, `7`, `7w`) → từ chối khi đặt (Task 5).
4. Đồng hồ máy sớm hơn `Released at` → coi là còn trong khoảng, không số âm, không crash (Task 4).
5. Mục lỗi gây hoàn tác (`Source` là `delivery-result`) bị `dismiss` → từ chối; mục có con trỏ `sig:` không tồn tại → checker bác (Task 3, 5).

## Chỗ plan tự đặt thêm (người xem khi duyệt plan)

1. **`delivery-result.md` thêm hai trường chỉ máy ghi, mặc định `none`: `Released at` và `Rolled back`** (spec §5.3 mới nói `Released at`; §5.4 bước 2 cần biết “đã hoàn tác ở `deploy`” mà `delivery-result` chưa có chỗ nói). SP6 sẽ điền cả hai; lát này chỉ đọc.
2. **Lượt tín hiệu nằm ở `evidence/signals.json`** (cùng chỗ với `test.json`, `review.json`), mỗi lượt `{"n", "at", "signals": [...]}`, chỉ thêm, không sửa.
3. **Lượt chấm agent `CAP-operate-02` dùng cơ chế `judge` sẵn có** (spec §8); khoá của lượt chấm gồm digest `evidence/signals.json`, nên lượt tín hiệu mới làm chấm lại.
4. **Cần ít nhất một lượt có ≥ 1 tín hiệu** thì stage mới xong khi bản phát hành chạy hết khoảng (ví dụ phạt của `CAP-operate-01`: không tín hiệu nào mà vẫn “xong”). Hoàn tác thì không cần.
5. **Tên lệnh:** `aw set head Window <n>d`, `aw set OPS-n Decision <new-work|dismiss: lý do|rollback>`, `aw start <tên> --target <nhánh> --ops <việc>:OPS-n`. Spec §5.5 cho phép đổi nếu va lệnh sẵn có; không thấy va.

## File Structure

| File | Việc |
|---|---|
| `src/aw/signals.py` (mới) | `Signal`, `SignalsError`, `read(raw) -> List[Signal]` |
| `src/aw/operate.py` (mới) | `now`, `parse_window`, `released`, `ends_at`, `observe`, lượt tín hiệu, `finished` |
| `src/aw/formats/operate.py` (mới) | `OPERATIONAL_FEEDBACK` (FileSpec) |
| `src/aw/formats/delivery.py` | thêm `Released at`, `Rolled back` vào `DELIVERY_RESULT` |
| `src/aw/formats/declaration.py` | kind `signals` ở stage `operate`, report `.json` bắt buộc |
| `src/aw/formats/__init__.py` | đăng ký `operational-feedback.md` |
| `src/aw/evidence.py` | tên `signals` → `evidence/signals.json` |
| `src/aw/pointers.py` | `sig:`; `OPS` ra khỏi `_LATER` |
| `src/aw/checks/operate.py` (mới) | `operate_01`, `operate_03`, `holds` |
| `src/aw/checks/registry.py` | `operate` vào `IMPLEMENTED`; bỏ `Pending` của `operate` |
| `src/aw/judge.py` | lượt chấm `operate` cho `CAP-operate-02` |
| `src/aw/loop.py` | `_operate_gate`; gọi từ `_stage` |
| `src/aw/commands.py`, `src/aw/cli.py`, `src/aw/work.py`, `src/aw/store.py` | `Window`/`Decision`/`Rollback` của người; `aw start --ops`; bỏ câu “thuộc lát” ở `_next` |
| `tests/engine/operate_data.py` (mới) | dựng việc đã merge có `delivery-result` đã phát hành, lệnh `signals` giả |

---

### Task 1: Hợp đồng `aw-signals/1`

**Files:** Create `src/aw/signals.py`; Test `tests/engine/test_signals.py`.

**Interfaces:**
- Produces: `@dataclass(frozen=True) class Signal: id: str; kind: str; name: str; at: str; text: str; value: Optional[float]`; `class SignalsError(Exception)`; `def read(raw: bytes) -> List[Signal]`; `MAX_SIGNALS = 5000`.

- [ ] **Step 1: Failing tests** (`test_signals.py`): `test_reads_a_valid_report` (hai tín hiệu, `value` có và không); `test_rejects_wrong_format`, `test_rejects_not_json`, `test_rejects_duplicate_ids`, `test_rejects_kind_outside_metric_log_alert`, `test_rejects_at_without_z_or_unparsable`, `test_rejects_a_secret_looking_text` (assert thông báo **không** chứa giá trị), `test_rejects_more_than_max_signals`, `test_rejects_control_characters`; mỗi cái `pytest.raises(SignalsError)`.
- [ ] **Step 2:** `.venv/bin/pytest tests/engine/test_signals.py -q` — đỏ (không có module).
- [ ] **Step 3: Implement** `read` theo `deps.read`/`deps._text` (dùng `secrets.scan_secrets`, giới hạn độ dài `MAX_TEXT = 300`, `at` kiểm bằng `datetime.strptime(..., "%Y-%m-%dT%H:%M:%SZ")`).
- [ ] **Step 4:** chạy lại — xanh; `mypy` sạch.
- [ ] **Step 5: Commit** `feat: hợp đồng tín hiệu aw-signals/1 (SP4d3 task 1)`.

### Task 2: Lời khai có lệnh `signals`; hai trường mới của `delivery-result`

**Files:** Modify `src/aw/formats/declaration.py` (`COMMAND_KINDS["signals"] = ("operate",)`, `REPORT_ENDINGS["signals"] = (".json",)`, `REPORT_REQUIRED` thêm `signals`), `src/aw/formats/delivery.py`, `src/aw/declaration.py` (accessor `Declaration.signals_command() -> Optional[Command]`); Test `tests/engine/test_declaration.py`, `tests/engine/test_formats_deploy.py`.

**Interfaces:**
- Produces: `Declaration.signals_command() -> Optional[Command]` (dòng `Kind` = `signals`, `Stage` = `operate`); `DELIVERY_RESULT` có `FieldSpec("Released at", default="none")` và `FieldSpec("Rolled back", default="none")`, đặt sau `Released version`.

- [ ] **Step 1: Failing tests:** `test_declares_a_signals_command_for_operate` (đọc được, accessor trả lệnh); `test_signals_for_another_stage_is_refused` (`Stage: verify` → vấn đề “chỉ khai cho stage `operate`”); `test_signals_needs_a_json_report`; `test_a_declaration_without_signals_still_reads` (không đòi, `signals_command()` là `None`); `test_delivery_result_reads_released_at_and_rolled_back` và `test_old_delivery_result_without_them_reads_as_none` (file cũ thiếu hai dòng vẫn parse, giá trị `none`).
- [ ] **Step 2:** chạy — đỏ.
- [ ] **Step 3: Implement.** `REQUIRED_KINDS` giữ nguyên. Trường mới `required=False` để kết quả đã ghi trước lát này còn đọc được.
- [ ] **Step 4:** `pytest tests --ignore=tests/engine/test_e2e.py -q` — xanh (kể cả `test_language_neutral`).
- [ ] **Step 5: Commit** `feat: lệnh signals trong lời khai, Released at và Rolled back (SP4d3 task 2)`.

### Task 3: Format `operational-feedback.md`, con trỏ `sig:`, checker `01` và `03`

**Files:** Create `src/aw/formats/operate.py`, `src/aw/checks/operate.py`; Modify `src/aw/formats/__init__.py`, `src/aw/pointers.py`, `src/aw/checks/registry.py` (mục `CAP-operate-01` máy, `CAP-operate-03` người; bỏ hai dòng `Pending` của `operate`); Test `tests/engine/test_formats_operate.py`, `tests/engine/test_checks_operate.py`, `tests/engine/test_pointers.py`.

**Interfaces:**
- Produces: `OPERATIONAL_FEEDBACK: FileSpec` (title `Operational feedback`; head `Window` `human=True, default="none"`; `ItemSpec("OPS", fields=(Source, Requirement(required=False), Rollback human default none, Decision human values ("new-work","dismiss") default none), …)` theo mẫu `formats/comments.py`); `checks.operate.operate_01(ctx) -> List[Finding]` (mỗi `OPS-n` có `Source` là con trỏ `sig:<n>.<id>` giải được trong `evidence/signals.json`, hay đúng `delivery-result`); `operate_03(ctx) -> List[Finding]` (mọi mục có `Decision`; mục `Source: delivery-result` chỉ nhận `new-work`); `holds(ctx) -> List[deploy.Hold]`.
- Consumes: `pointers.ITEM_FILES["OPS"] = "operational-feedback.md"`; `evidence.load(ctx, "signals")` (Task 4 thêm tên; trong task này dùng JSON dựng tay).

- [ ] **Step 1: Failing tests.** Format: `test_skeleton_round_trips`, `test_a_hand_written_decision_is_not_accepted_as_machine_field` (trường † đúng theo schema). Checker: `test_operate_01_accepts_an_item_pointing_at_a_stored_signal`, `test_operate_01_rejects_a_pointer_to_a_missing_signal` (`sig:1.nope`), `test_operate_01_rejects_an_item_with_no_source`, `test_operate_03_flags_an_undecided_item`, `test_a_rollback_caused_item_cannot_be_dismissed`. Con trỏ: `test_sig_pointer_resolves`, `test_ops_item_is_read_now` (`OPS-1` không còn “thuộc SP4d”).
- [ ] **Step 2:** chạy — đỏ.
- [ ] **Step 3: Implement.** Đăng ký file trong `ARTIFACT_FILES`; `pointers._LATER` bỏ `OPS`; `registry.py` không còn `Pending` cho `operate`, nhưng `IMPLEMENTED` chưa thêm `operate` (Task 6) — vì vậy checker chưa chạy trên luồng.
- [ ] **Step 4:** cả suite xanh, `test_registry` đạt (đúng một mục mỗi capability).
- [ ] **Step 5: Commit** `feat: operational-feedback, con trỏ sig, checker operate 01 và 03 (SP4d3 task 3)`.

### Task 4: Khoảng theo dõi và lượt tín hiệu

**Files:** Create `src/aw/operate.py`; Modify `src/aw/evidence.py` (`SIGNALS_FILE = "evidence/signals.json"`, `_FILES["signals"]`); Test `tests/engine/test_operate.py`, dữ liệu `tests/engine/operate_data.py`.

**Interfaces:**
- Produces: `now() -> datetime` (UTC, có tzinfo; test `monkeypatch`); `parse_window(text: str) -> Optional[timedelta]` (`7d`, `12h`; `None` nếu hỏng); `released_at(ctx) -> Optional[datetime]` (đọc `Released at` của `delivery-result.md` trên `aw-records`, qua `records.read`); `rolled_back(ctx) -> bool`; `ends_at(ctx) -> Optional[datetime]`; `in_window(ctx) -> bool` (đồng hồ < `Released at` thì `True`); `observe(ctx) -> Tuple[Optional[int], Optional[str]]` (chạy `signals_command()` qua `machine_runs.run_command`, `ok_codes=(0,)`, đọc `signals.read`, thêm một lượt vào `evidence/signals.json`; trả `(số lượt, None)` hay `(None, nguyên nhân)`); `rounds(ctx) -> List[Dict[str, Any]]`; `signal_count(ctx) -> int`.
- Consumes: `Declaration.signals_command` (Task 2), `signals.read` (Task 1).

- [ ] **Step 1: Failing tests:** `test_parse_window` (`7d` → 7 ngày, `12h`; `0d`, `-1d`, `7`, `7w`, `` → `None`); `test_ends_at_is_release_plus_window`; `test_clock_before_release_counts_as_in_window`; `test_observe_stores_a_round` (lệnh giả in JSON hợp lệ → `evidence/signals.json` có lượt 1, commit); `test_observe_appends_and_never_rewrites_a_round`; `test_observe_with_non_json_output_reports_why_and_stores_nothing`; `test_observe_with_a_secret_in_a_signal_stores_nothing`; `test_observe_without_a_signals_command_says_to_declare_one`; `test_command_that_edits_the_tree_is_refused` (do `run_command` đã kiểm).
- [ ] **Step 2:** chạy — đỏ.
- [ ] **Step 3: Implement.** Mỗi lượt `{"n", "at": now().strftime(...), "signals": [asdict(s) ...]}`; ghi bằng `evidence.save(ctx, "signals", …)` (tự thêm `format`, `work`).
- [ ] **Step 4:** xanh; `mypy` sạch.
- [ ] **Step 5: Commit** `feat: khoảng theo dõi và lượt tín hiệu của operate (SP4d3 task 4)`.

### Task 5: Lệnh của người: `Window`, `Decision`, `Rollback`, và `aw start --ops`

**Files:** Modify `src/aw/commands.py` (`HUMAN_FIELDS`: `("Window", HEAD): "operational-feedback"`, `("Decision", "OPS")`, `("Rollback", "OPS")`; `_NO_STAGE_CHECK` thêm `operational-feedback`; `set_field` kiểm `Window` bằng `operate.parse_window`; `Decision: dismiss: <lý do>` dùng `_WITH_REASON`), `src/aw/cli.py` (`start --ops`), `src/aw/work.py` (`start(..., ops: Optional[str])`: ghi một dòng nguồn `Kind: operate`, `Ref` = `<việc>:OPS-n`, bản chữ lấy từ mô tả mục), `src/aw/store.py` nếu `_KINDS` đòi chỗ; Test `tests/engine/test_people.py`, `tests/engine/test_work.py`, `tests/engine/test_cli.py`.

**Interfaces:**
- Produces: `aw set head Window <n>d|<n>h`; `aw set OPS-n Decision new-work|dismiss: <lý do>`; `aw set OPS-n Rollback <yes|no>` (trường † ghi quyết định hoàn tác, chưa chạy gì); `work.start(git, name, target, from_branch=None, ops=None)`.
- Consumes: `operate.parse_window` (Task 4), `OPERATIONAL_FEEDBACK` (Task 3).

- [ ] **Step 1: Failing tests:** `test_set_window_refuses_a_bad_value` (`0d`, `7`, `7w`); `test_set_window_needs_a_person` (console không phải terminal → từ chối, như `Release`); `test_set_decision_dismiss_needs_a_reason`; `test_set_decision_on_a_rollback_item_refuses_dismiss`; `test_start_with_ops_records_an_operate_source` (nguồn `Kind: operate`, `Ref` trỏ `OPS-n` của việc cũ; việc mới parse được); `test_start_with_an_unknown_ops_is_refused`; `test_start_with_ops_of_an_undecided_item_is_refused` (chỉ mục `new-work` mới bắt đầu việc được).
- [ ] **Step 2:** chạy — đỏ.
- [ ] **Step 3: Implement.** `--ops` đọc `operational-feedback.md` của việc nguồn trên nhánh `aw/<việc>` (đã có `target_refs`/`records` để đọc nhánh khác; tránh checkout). Không chấp nhận chữ của mục làm “lời người”: nguồn là `operate`, không phải `person`.
- [ ] **Step 4:** xanh; `mypy` sạch.
- [ ] **Step 5: Commit** `feat: lệnh của người cho operate và aw start --ops (SP4d3 task 5)`.

### Task 6: Lượt chấm agent và cổng của stage trong vòng lặp

**Files:** Modify `src/aw/judge.py` (thêm `PASSES["operate"]` cho `CAP-operate-02`; khoá gồm digest `evidence/signals.json`; gói của lượt chấm chứa các tín hiệu đã lưu và tiêu chí chấp nhận của `requirements.md`), `src/aw/checks/registry.py` (`IMPLEMENTED` thêm `operate`; `SLICE` bỏ `operate`), `src/aw/loop.py` (`STAGE_OPERATE`, `_operate_gate`, nhánh trong `_stage`), `src/aw/cli.py` (bỏ nhánh in “thuộc lát” ở `_next`/`status`), `src/aw/packages.py` nếu gói theo stage cần mục `operate`; Test `tests/engine/test_loop_operate.py`.

**Interfaces:**
- Produces: `loop._operate_gate(run: _Run, ctx: Context) -> Tuple[Optional[Step], Context]`; bước theo thứ tự spec §5.4: (1) `delivery.md` có `Release: no` → `None` (xong); (2) `Rolled back` khác `none` → máy ghi `OPS-1` (`Source: delivery-result`) nếu chưa có, rồi chờ người quyết; (3) `Window` còn `none` → `Step(..., "human", ["Window"], …)`; (4) còn trong khoảng và `run.act` → `operate.observe`; lỗi → `Step(..., "human", [why], …)`; (5) `judge.passes` như `_stage`; (6) `holds(ctx)` của Task 3 → bước người; (7) còn khoảng → `Step(..., "human", ["theo dõi"], "còn theo dõi tới <giờ>")`; hết khoảng, mọi mục quyết, và (≥ 1 tín hiệu hoặc đã hoàn tác) → `None`.
- Consumes: `operate.*` (Task 4), `checks.operate.holds` (Task 3), `deploy_checks.Hold`.

- [ ] **Step 1: Failing tests** (`test_loop_operate.py`, dựng bằng `operate_data`, đồng hồ giả): `test_release_no_is_done_at_once`; `test_without_a_window_the_person_is_asked`; `test_inside_the_window_it_observes_then_waits_with_the_end_time`; `test_peek_does_not_run_the_command` (`next` mới chạy; `status` thì không); `test_a_failing_signals_command_stops_with_its_cause`; `test_an_agent_item_is_asked_for_after_new_signals` (lượt tín hiệu mới làm lượt chấm lỗi thời); `test_an_undecided_item_blocks_the_end`; `test_window_over_with_no_signal_at_all_is_not_done` (Review Focus 2); `test_rolled_back_release_creates_ops1_and_needs_new_work`; `test_done_when_window_over_and_all_items_decided`; `test_next_after_done_reports_done_not_unimplemented`.
- [ ] **Step 2:** chạy — đỏ.
- [ ] **Step 3: Implement** như Interfaces; khung `_stage` kiểm lời khai và chỗ dang dở như các stage khác trước khi vào cổng. `peek` (`run.act` sai) không chạy lệnh, không ghi.
- [ ] **Step 4:** cả suite xanh, `mypy` sạch, `python -m aw_compiler check --root interface` sạch.
- [ ] **Step 5: Commit** `feat: stage operate trong vòng lặp, lượt chấm CAP-operate-02 (SP4d3 task 6)`.

### Task 7: Kịch bản đầu cuối trên `.pyz` và đóng lát

**Files:** Modify `tests/engine/e2e_driver.py` (chỉ nếu cần thêm bước; giữ độc lập, chỉ `import aw` từ `.pyz`), `tests/engine/test_e2e.py`; Modify `PROGRESS.md`, `docs/decisions.md`, `docs/plans/SP4d3-operate.md` (mục “Kết quả”), `docs/specs/SP4d3-operate.md` nếu có sai lệch.

- [ ] **Step 1: Viết hai kịch bản e2e:** (a) `test_operate_release_no_is_done` — việc đã merge với `Release: no` → `aw next` nói xong, không tạo `operational-feedback.md`; (b) `test_operate_full_loop` — `delivery-result` dựng sẵn có `Released at`, lệnh `signals` là script in JSON cố định (dùng `sys.executable`, không shell), người đặt `Window` và `Decision` qua console có kịch bản, một mục `new-work`, rồi `aw start --ops` mở việc mới có nguồn `operate`.
- [ ] **Step 2:** `python tools/build.py --out dist/aw.pyz && AW_PYZ=dist/aw.pyz .venv/bin/pytest tests/engine/test_e2e.py -k operate -q` — đạt.
- [ ] **Step 3:** chạy đủ: `pytest --ignore=tests/engine/test_e2e.py`, `mypy`, `python -m aw_compiler check --root interface`, build hai lần cùng sha256.
- [ ] **Step 4:** cập nhật `PROGRESS.md` (bảng SP4d, **Bước tiếp theo**: người thử repo thật; kế SP4d4), `docs/decisions.md` một mục mới (số kế tiếp; xong code; ghi rõ rà chỉ là tự rà nếu chưa có người rà), đánh dấu `Chưa làm` còn lại (chạy hoàn tác thật, `Release: yes`: SP6).
- [ ] **Step 5: Commit** `test: e2e operate; docs: SP4d3 xong code (SP4d3 task 7)`.

## Tự rà plan

- **Phủ spec:** §5.1 → Task 2; §5.2 → Task 1, 4; §5.3 → Task 2, 3; §5.4 bảy bước → Task 6; §5.5 → Task 5; §5.6 → Task 3, 6; §6 → test từng task và Task 7. Mọi điều §7 có chỗ: 1 (Task 2), 2 và 3 (Task 4, 6), 4 (Task 5), 5 (Task 4).
- **Nhất quán tên:** `signals_command`, `observe`, `parse_window`, `holds`, `_operate_gate` giống nhau ở mọi task.
- **Chưa kiểm được trên luồng thật:** chỉ nhánh `Release: no` (spec §1); nhánh có tín hiệu chạy bằng dữ liệu dựng sẵn cho tới SP6.
