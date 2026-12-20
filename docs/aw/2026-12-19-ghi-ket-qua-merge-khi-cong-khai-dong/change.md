# Change

## Outside plan

| File | Task | Reason |
|---|---|---|
| `src/aw/checks/__init__.py` | `TSK-4` | sửa một dòng khi TSK-4 còn mở: `mypy` strict từ chối `declaration.__version__` (mô-đun đó không xuất ra tên này), nên lấy phiên bản engine đang chạy qua `aw.__version__`; hành vi như TSK-2 đã thiết kế |
| `tests/engine/test_loop_deploy.py` | `TSK-4` | theo dòng sửa trên: test giả engine khác phiên bản đặt cả `aw.__version__` lẫn `declaration.__version__` |
| `tests/engine/test_loop_operate.py` | `TSK-4` | theo dòng sửa trên: test giả engine khác phiên bản đặt cả `aw.__version__` lẫn `declaration.__version__` |

## Modified tests

| Test | Action | Reason |
|---|---|---|
| `tests/engine/test_declaration.py` | modified | thêm test đọc lời khai không kiểm phiên bản engine (TSK-1) |
| `tests/engine/test_loop_deploy.py` | modified | thêm test vòng chạy đi tiếp sau merge và các test giữ cổng (TSK-2) |
| `tests/engine/test_loop_operate.py` | modified | thêm test `operate` với `Release: yes` qua cổng đóng (TSK-3) |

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
