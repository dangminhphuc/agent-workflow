# Requirements
- Proposed risk: normal
- Risk reason: sửa một thông báo của kiểm máy trong engine (`src/aw/keep.py`) kèm unit test; không đụng mã sản xuất của repo đích, không mở đường xử lý dữ liệu hay quyền mới.
- Risk: none

## REQ-1 — Sau khi danh sách kết luận được giữ rỗng, thông báo của kiểm nói rõ danh sách rỗng
- Sources: src:1.1, src:2.1
- Durable: no

Khi một lượt rà bị từ chối hay mở lại mà không còn kết luận nào được giữ, nếu một dòng của báo cáo
vẫn ghi `Kept from` thì thông báo của kiểm phải nói rõ danh sách được giữ đang rỗng — không còn kết
luận nào được giữ — thay vì câu hiện tại "…mà không có trong danh sách được giữ" (`src/aw/keep.py`
quanh dòng 207), câu dễ hiểu nhầm khi danh sách rỗng.

### Criteria
- Unit test: dựng báo cáo có một dòng ghi `Kept from` và danh sách kept rỗng → thông báo của kiểm
  nêu rõ danh sách được giữ rỗng; test này đỏ ở bản chưa sửa và xanh sau khi sửa.
- Danh sách kept còn kết luận mà dòng không có trong đó → thông báo vẫn nêu đúng dòng vi phạm
  (hành vi cũ không đổi).

## Out of scope

| Paragraph | Reason |
|---|---|

## No abuse cases

Không có: thay đổi chỉ sửa một thông báo của kiểm máy, không mở đường xử lý dữ liệu hay quyền mới nào.

## Skipped stages

| Stage | Reason |
|---|---|

## Escaped defect
- Caused by earlier change: yes
- Change: `f915354` (SP4c1 Task 3, lần đầu đưa kiểm keep vào `src/aw/keep.py`)
- Missed by: unit kiểm của SP4c1 không có ca danh sách kept rỗng sau khi lượt bị từ chối
- Why: lần thử repo 1 đi qua bằng ủy quyền, agent sửa báo cáo theo khung nên tình huống này không thành chặn
- Proposal: unit kiểm mở lượt với danh sách kept rỗng, asserting thông báo nêu rõ danh sách rỗng
