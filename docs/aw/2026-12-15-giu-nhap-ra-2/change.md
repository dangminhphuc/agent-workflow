# Change

## Outside plan

| File | Task | Reason |
|---|---|---|

## Modified tests

| Test | Action | Reason |
|---|---|---|
| tests/engine/test_review.py | none | hai test thêm cuối file; các test khác của file không đổi |
| test:tests/engine/test_review.py::test_reopening_the_same_number_keeps_the_draft_being_written | added | REQ-1: mở lượt cùng số giữ nháp soạn dỡ từng byte, lời bằng chứng nêu rõ giữ |
| test:tests/engine/test_review.py::test_opening_with_no_draft_writes_the_frame | added | giữ hành vi cũ: nháp chưa có thì khung được ghi như trước |
| test:tests/engine/test_review_draft.py::test_reopening_the_same_number_keeps_the_draft_being_written | added | test tái hiện của INV-008, để file riêng mới được `aw repro` overlay lên điểm xuất phát |

## Tests

| Requirement | Test |
|---|---|
| REQ-1 | test:tests/engine/test_review_draft.py::test_reopening_the_same_number_keeps_the_draft_being_written |
| REQ-1 | test:tests/engine/test_review.py::test_reopening_the_same_number_keeps_the_draft_being_written |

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
