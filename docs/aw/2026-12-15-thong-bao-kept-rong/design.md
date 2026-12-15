# Design

## DES-1 — Sửa thông báo của kiểm keep khi danh sách được giữ rỗng
- Serves: REQ-1

`src/aw/keep.py`, vòng kiểm các dòng `Kept from` (quanh dòng 207): khi danh sách kết luận được giữ
của section đang xét rỗng, thông báo của kiểm đổi thành nói rõ danh sách được giữ rỗng — không còn
kết luận nào được giữ — thay vì "…mà không có trong danh sách được giữ". Khi danh sách còn kết luận
và dòng không có trong đó, thông báo giữ nguyên nghĩa cũ (nêu đúng dòng vi phạm). Không đổi logic so
khớp, không đổi khuôn báo cáo rà; chỉ đổi chữ của một thông báo. Unit test mới phủ cả hai ca
(danh sách rỗng / danh sách còn kết luận).

## Existing code

- `src/aw/keep.py` — hàm kiểm kết luận được giữ của báo cáo rà (vòng `for row in rows:` quanh dòng 205–211): với mỗi dòng báo cáo ghi `Kept from` mà không nằm trong danh sách được giữ (không nguyên và không ghi ở `## Not kept`), chặn lưu bằng thông báo "dòng `%s` ghi `Kept from` mà không có trong danh sách được giữ".
- `src/aw/keep.py` — danh sách được giữ lấy từ entry của lượt trong `evidence/review.json` (trường `kept`); sau khi lượt bị từ chối hay mở lại, danh sách này rỗng — đúng tình huống phát hiện 5 của D-151.

## Knowledge

Không có tri thức bền vững liên quan: thay đổi không dựa vào và không đi ngược quyết định nào đã
giữ thành tri thức.
