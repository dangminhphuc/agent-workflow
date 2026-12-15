# Requirements
- Proposed risk: normal
- Risk reason: việc chỉ đổi cách `aw source add` lọc chữ người duyệt gõ trong `_typed` (`src/aw/work.py`); lời khai ghi `Sensitive code: none`, và không đụng quyền, khoá hay secret.
- Risk: none

## REQ-1 — Nguồn người duyệt lưu xuống không còn marker bracketed-paste
- Sources: src:1.1
- Kind: preserve
- Durable: no

Khi người duyệt dán nhiều dòng vào `aw source add`, nội dung đã lưu không chứa chuỗi điều khiển `ESC[200~` hay `ESC[201~`. Mọi phần còn lại của lời được giữ nguyên từng byte.

### Criteria
- Nhập có chuỗi `ESC[200~` hoặc `ESC[201~` ở bất kỳ dòng nào: file nguồn đã lưu không chứa hai chuỗi đó.
- Nhập không có hai chuỗi đó: nội dung đã lưu bằng đúng nội dung đã gõ, từng byte.
- Có một unit test tái hiện lỗi: trên mã chưa sửa test đỏ, trên mã đã sửa test xanh.

## Out of scope

| Paragraph | Reason |
|---|---|
| src:1.1 — "cả hai nguồn của việc 2026-12-15-thong-bao-kept-rong đều dính" | Hai nguồn đó thuộc việc khác, không nằm trong work item này; việc này chỉ sửa mã `_typed`. |

## No abuse cases

Không có tình huống lạm dụng: việc chỉ bỏ hai chuỗi điều khiển khỏi lời người duyệt tự gõ; không mở quyền, không đổi nơi lưu, không đổi đường đi của dữ liệu. Mức rủi ro là `normal`, nên không cần ghi tình huống lạm dụng.

## Skipped stages

| Stage | Reason |
|---|---|
| none | none |

## Escaped defect
- Caused by earlier change: unknown
- Why: nguồn không nói mã nào gây ra lỗi. `_typed` hiện không có bước lọc chuỗi bracketed-paste, nhưng chưa có bằng chứng nào cho thấy một thay đổi trước đó đã bỏ bước đó, nên chưa khẳng định đây là hồi quy.
