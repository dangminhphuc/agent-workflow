# Change

## Outside plan

| File | Task | Reason |
|---|---|---|
| tests/engine/test_source_paste.py | none | Test tái hiện lỗi của REQ-1 (TSK-1). INV-008 chạy test này trên mã chưa sửa, nên test phải nằm trong file mới; file này được tách khỏi `tests/engine/test_work.py` sau khi TSK-1 đã xong. |
| tests/engine/test_work.py | none | Test không tái hiện (giữ nguyên byte) của REQ-1 (TSK-1) được thêm sau khi TSK-1 đã xong, cùng đợt với file test tái hiện. |

## Modified tests

| Test | Action | Reason |
|---|---|---|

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
| REQ-1 | tests/engine/test_source_paste.py::test_source_add_drops_bracketed_paste_markers |
| REQ-1 | tests/engine/test_work.py::test_source_add_keeps_text_without_markers_byte_for_byte |
