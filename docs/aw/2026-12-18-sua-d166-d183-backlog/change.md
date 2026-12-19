# Change

## Outside plan

| File | Task | Reason |
|---|---|---|
| `tests/engine/test_checks_change.py` | TSK-4 | test đặt cạnh fixture `ran`/`said` sẵn có của nhóm test kiểm `implement` (mã test, không phải mã production) |
| `tests/engine/test_review_fixes.py` | TSK-4 | stub `run_tests` trong test cập nhật theo signature mới (thêm tham số `decl` của TSK-2) |
| `tests/engine/test_keep.py` | TSK-5 | test đặt cạnh các test kept có sẵn với helper `started`/`approved_round` (mã test, không phải mã production) |

## Modified tests

| Test | Action | Reason |
|---|---|---|
| `tests/engine/test_packages.py` | modified | thêm test rule `CAP-plan-09` chấm bản chép hiện hành (TSK-1) |
| `tests/engine/test_repro.py` | modified | thêm test lượt base đọc lời khai HEAD, khóa `base_key`, cảnh báo thời gian (TSK-2) |
| `tests/engine/test_sync.py` | modified | thêm test chữ lý do SYNC nêu bước reject trước (TSK-3) |
| `tests/engine/test_checks_change.py` | modified | thêm test gợi ý khai theo file và ví dụ INV-006 (TSK-4) |
| `tests/engine/test_review_fixes.py` | modified | stub `run_tests` nhận thêm tham số `decl` (TSK-4) |
| `tests/engine/test_keep.py` | modified | thêm test thông báo kept rỗng (TSK-5) |
| `tests/engine/test_checks_breakdown.py` | modified | thêm test INV-013 chỉ dẫn bảng rỗng (TSK-6) |
| `tests/engine/test_loop_verify.py` | modified | thêm test gói nêu artifact hết hiệu lực (TSK-7) |

## Suppressions

| Location | Reason |
|---|---|
| `code:tests/engine/test_repro.py#L17` | `noqa: F401` cho `at_implement` — fixture pytest dùng qua tên tham số, không phải import thừa |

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
| REQ-1 | `test:tests/engine/test_repro.py::test_base_run_uses_the_head_declaration_commands` |
| REQ-1 | `test:tests/engine/test_repro.py::test_base_run_is_redone_when_the_head_declaration_changes` |
| REQ-2 | `test:tests/engine/test_packages.py::test_plan_judge_package_says_only_the_current_transcript_is_judged` |
| REQ-3 | `test:tests/engine/test_sync.py::test_sync_reason_says_the_person_rejects_the_work_item_first` |
| REQ-4 | `test:tests/engine/test_checks_change.py::test_04_edited_file_message_suggests_declaring_by_file` |
| REQ-5 | `test:tests/engine/test_checks_change.py::test_inv_006_message_shows_an_example_from_the_last_report` |
| REQ-9 | `test:tests/engine/test_repro.py::test_repro_says_the_base_run_takes_long` |
| REQ-6 | `test:tests/engine/test_keep.py::test_check_says_when_the_kept_list_is_empty` |
| REQ-7 | `test:tests/engine/test_checks_breakdown.py::test_inv013_the_none_sentinel_is_said_as_an_empty_table` |
| REQ-8 | `test:tests/engine/test_loop_verify.py::test_next_says_what_made_the_round_stale` |
