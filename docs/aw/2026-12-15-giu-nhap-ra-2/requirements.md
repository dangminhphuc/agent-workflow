# Requirements
- Proposed risk: normal
- Risk reason: sửa hành vi mở lượt rà trong engine (nháp soạn dỡ của agent bị mất); không đụng mã sản xuất của repo đích, phạm vi một hàm và các unit kiểm của nó
- Risk: none

## REQ-1 — Mở lượt rà số n không mất nháp `review/<n>.md` đang soạn dỡ
- Sources: src:1.1, src:1.2, src:1.3, src:2.1
- Kind: preserve
- Durable: no

Khi mở lượt rà số `n` (lượt mới hay mở lại), engine chỉ ghi khung vào nháp `.aw/draft/<tên>/review/<n>.md`
khi nháp của cùng số chưa tồn tại; nháp đang soạn dỡ có sẵn phải được giữ nguyên từng byte và lượt mở phải
nêu rõ điều đó trong câu trả lời của mình.

### Criteria
- Đơn vị kiểm tái hiện lỗi: tạo nháp `review/1.md` có nội dung soạn dỡ, gọi đường mở lượt 1, nội dung nháp
  giữ nguyên từng byte; test này đỏ ở điểm xuất phát (commit `cf00f542`) và xanh sau khi sửa.
- Khi nháp cùng số không có, khung được ghi như trước (unit kiểm hành vi cũ giữ nguyên).

## Out of scope

| Paragraph | Reason |
|---|---|

## No abuse cases

Không có: thay đổi không mở đường xử lý dữ liệu hay quyền mới nào; nháp là file của worktree do agent viết qua `aw save`.

## Skipped stages

| Stage | Reason |
|---|---|

## Escaped defect
- Caused by earlier change: yes
- Change: `f915354` (SP4c1 Task 3, lần đầu đưa `open_round` vào `src/aw/review.py`)
- Missed by: unit kiểm của SP4c1 chỉ mở lượt trên nháp trống, không có ca mở lượt khi nháp cùng số đã có
- Why: lần thử repo 1 đi qua hai vòng bằng ủy quyền D-149, agent viết lại nháp theo khung nên mất mát không thành chặn; mã mới không được đọc lại với ca này
- Proposal: unit kiểm mở lượt khi nháp cùng số đang có, asserting giữ nguyên byte; và thông báo của lượt mở nêu rõ nháp được giữ
