# Change

## Outside plan

| File | Task | Reason |
|---|---|---|
| `src/aw/checks/__init__.py` | `TSK-4` | sửa một dòng khi TSK-4 còn mở: `mypy` strict từ chối `declaration.__version__` (mô-đun đó không xuất ra tên này), nên lấy phiên bản engine đang chạy qua `aw.__version__`; hành vi như TSK-2 đã thiết kế |
| `tests/engine/test_loop_deploy.py` | `TSK-4` | theo dòng sửa trên: test giả engine khác phiên bản đặt cả `aw.__version__` lẫn `declaration.__version__` |
| `tests/engine/test_loop_operate.py` | `TSK-4` | theo dòng sửa trên: test giả engine khác phiên bản đặt cả `aw.__version__` lẫn `declaration.__version__` |
| `src/aw/packages.py` | `TSK-5` | làm khi TSK-5 mở theo kế hoạch trước lượt chấm `breakdown-6`; theo kế hoạch hiện hành phần này thuộc TSK-7 |
| `tests/engine/test_loop.py` | `TSK-5` | như trên: `test_next_json_shape` cập nhật theo khóa `warnings`; nay thuộc TSK-7 |
| `tests/engine/test_loop_operate.py` | `TSK-5` | như trên: phần khẳng định hai phiên bản ở test của REQ-2; nay thuộc TSK-7, task đó chỉ thêm một đoạn kiểm `aw next --json` |

## Modified tests

| Test | Action | Reason |
|---|---|---|
| `tests/engine/test_declaration.py` | modified | thêm test đọc lời khai không kiểm phiên bản engine (TSK-1) |
| `tests/engine/test_loop_deploy.py` | modified | thêm test vòng chạy đi tiếp sau merge và các test giữ cổng (TSK-2); thêm test lý do khi cổng đóng vì mã băm và test phép nhận merge của `_merge_on_target`, siết khẳng định hai phiên bản và thêm đoạn `aw next --json` ở test của REQ-1 (TSK-5) |
| `tests/engine/test_loop_operate.py` | modified | thêm test `operate` với `Release: yes` qua cổng đóng (TSK-3); siết khẳng định hai phiên bản ở test đó (TSK-5) |
| `tests/engine/test_loop.py` | modified | `test_next_json_shape` theo khóa `warnings` mới của `aw next --json` (TSK-5) |

## Suppressions

| Location | Reason |
|---|---|

## New dependencies

| Name | Version | Decision or reason |
|---|---|---|

## Library versions

| Name | Old | New |
|---|---|---|

## Knowledge

| Item | Document |
|---|---|

## Tests

| Requirement | Test |
|---|---|
| REQ-1 | `test:tests/engine/test_loop_deploy.py::test_merged_work_finishes_though_the_target_moved_the_engine_on` |
| REQ-1 | `test:tests/engine/test_declaration.py::test_other_engine_version_is_read_when_the_engine_is_not_checked` |
| REQ-1 | `test:tests/engine/test_declaration.py::test_engine_not_checked_leaves_the_pin_alone_too` |
| REQ-2 | `test:tests/engine/test_loop_operate.py::test_a_released_work_is_watched_though_the_target_moved_the_engine_on` |
| REQ-3 | `test:tests/engine/test_loop_deploy.py::test_merged_work_finishes_though_the_target_moved_the_engine_on` |
| REQ-4 | `test:tests/engine/test_loop_deploy.py::test_the_gate_stands_until_the_change_is_on_the_target` |
| REQ-4 | `test:tests/engine/test_loop_deploy.py::test_the_gate_stands_when_the_declaration_at_base_has_a_part_not_approved` |
| REQ-4 | `test:tests/engine/test_loop_deploy.py::test_the_gate_stands_again_after_a_sync_of_a_merged_work` |
| REQ-4 | `test:tests/engine/test_declaration.py::test_engine_not_checked_keeps_every_other_check_on` |
| REQ-4 | `test:tests/engine/test_declaration.py::test_engine_not_checked_still_lists_the_parts_not_approved` |
| REQ-4 | `test:tests/engine/test_declaration.py::test_other_engine_version_is_refused` |
| REQ-5 | `test:tests/engine/test_docs.py::test_the_declaration_rules_tell_of_the_way_past_the_gate_after_a_merge` |
| REQ-6 | `test:tests/engine/test_docs.py::test_the_key_that_reuses_the_run_at_the_base_is_written_whole` |
| REQ-6 | `test:tests/engine/test_docs.py::test_the_prometheus_sample_no_longer_says_it_was_never_run` |
| REQ-1 | `test:tests/engine/test_loop_deploy.py::test_the_way_past_the_gate_sees_the_merge_as_deploy_does` |
| REQ-3 | `test:tests/engine/test_loop_deploy.py::test_the_reason_names_the_hash_when_the_gate_closed_on_the_pin` |
| REQ-3 | `test:tests/engine/test_docs.py::test_the_json_of_next_is_written_to_carry_its_warnings` |
| REQ-5 | `test:tests/engine/test_docs.py::test_the_engine_note_names_the_one_work_that_goes_on_with_the_new_engine` |
| REQ-5 | `test:tests/engine/test_docs.py::test_the_anti_goal_of_the_pin_names_the_exception_after_a_merge` |
