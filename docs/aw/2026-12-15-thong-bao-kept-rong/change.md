# Change

## Outside plan

| File | Task | Reason |
|---|---|---|
| tests/engine/test_keep_empty_message.py | TSK-1 | file test tái hiện của INV-008: `aw repro` đòi file mới so với điểm xuất phát, nên để ngoài phần `Code` khai của task |

## Modified tests

| Test | Action | Reason |
|---|---|---|
| tests/engine/test_keep.py | none | một test thêm cuối file; các test khác của file không đổi |
| test:tests/engine/test_keep.py::test_kept_from_when_nothing_kept_says_the_list_is_empty | added | REQ-1: danh sách kept rỗng thì thông báo nêu rõ danh sách rỗng; đỏ trước sửa, xanh sau sửa |
| test:tests/engine/test_keep_empty_message.py::test_kept_from_when_nothing_kept_says_the_list_is_empty | added | test tái hiện của INV-008, để file riêng mới được `aw repro` overlay lên điểm xuất phát |

## Tests

| Requirement | Test |
|---|---|
| REQ-1 | test:tests/engine/test_keep.py::test_kept_from_when_nothing_kept_says_the_list_is_empty |
| REQ-1 | test:tests/engine/test_keep.py::test_added_kept_row_refused |
| REQ-1 | test:tests/engine/test_keep_empty_message.py::test_kept_from_when_nothing_kept_says_the_list_is_empty |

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
