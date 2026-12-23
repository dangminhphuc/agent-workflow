# Change

## Outside plan

| File | Task | Reason |
|---|---|---|

## Modified tests

| Test | Action | Reason |
|---|---|---|
| `tests/engine/test_merge_and_release_messages.py` | added | file mới của thay đổi, test tái hiện nằm ở đây (INV-008): ba test đỏ ở điểm xuất phát (cấp `merged.find`, cảnh báo qua cổng, chủ đề commit của `confirm rollback`) và ba test giữ hành vi cũ (TSK-1); thêm một test đọc trang hướng dẫn (TSK-2) |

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
| REQ-1 | `test:tests/engine/test_merge_and_release_messages.py::test_the_merge_named_is_the_one_the_branch_had_when_it_was_merged` |
| REQ-1 | `test:tests/engine/test_merge_and_release_messages.py::test_the_warning_past_the_gate_keeps_naming_the_merge_of_the_result` |
| REQ-1 | `test:tests/engine/test_merge_and_release_messages.py::test_the_merge_named_is_the_head_while_the_branch_stands` |
| REQ-1 | `test:tests/engine/test_merge_and_release_messages.py::test_the_merge_named_is_the_reviewed_commit_without_a_branch` |
| REQ-2 | `test:tests/engine/test_merge_and_release_messages.py::test_the_commit_of_confirm_rollback_says_there_is_a_release` |
| REQ-2 | `test:tests/engine/test_merge_and_release_messages.py::test_the_commit_of_confirm_rollback_says_no_release` |
| REQ-1 | `test:tests/engine/test_merge_and_release_messages.py::test_the_guide_no_longer_prints_the_reviewed_commit` |
