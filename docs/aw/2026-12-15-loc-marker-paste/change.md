# Change

## Outside plan

| File | Task | Reason |
|---|---|---|
| tests/engine/test_source_paste.py | none | Test của REQ-1 (TSK-1). INV-008 chạy test tái hiện trên mã chưa sửa, nên test phải nằm trong file mới; file này được tách khỏi `tests/engine/test_work.py` sau khi TSK-1 đã xong. |
| tests/engine/test_work.py | none | Đưa lại về đúng nội dung điểm xuất phát: hai test đã thêm trong TSK-1 được chuyển sang `tests/engine/test_source_paste.py`, và commit trước đó còn chứa chúng. |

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
| REQ-1 | test:tests/engine/test_source_paste.py::test_source_add_drops_bracketed_paste_markers |
| REQ-1 | test:tests/engine/test_source_paste.py::test_source_add_keeps_text_without_markers_byte_for_byte |
