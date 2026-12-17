# Requirements
- Proposed risk: normal
- Risk reason: chỉ đổi chữ gói agent cho stage `implement` (src/aw/packages.py) và test kèm theo; `Sensitive code` của lời khai repo là `none`, không đổi hành vi máy checks hay quyền chạy lệnh.
- Risk: none

## REQ-1 — Gói stage `implement` nêu tường minh trình tự làm một task
- Sources: src:1.3
- Durable: no

Gói mà `aw next` in ở stage `implement` phải nêu đủ bốn bước của trình tự một task, đúng thứ tự như nguồn ghi.

### Criteria
- Mở gói ở stage `implement` (khi chưa mở task nào và khi đang mở task) đều thấy một mục trình tự gồm đúng bốn bước theo thứ tự: (1) `aw task start TSK-n`; (2) sửa đúng phần `Code` của task; (3) khai file đổi ngoài `Code` vào bảng `## Outside plan` của `change.md`; (4) `aw task done` kèm chữ rằng engine tự commit rồi chạy `Proof`.

## REQ-2 — Gói nêu hậu quả của việc bỏ `aw task start`
- Sources: src:1.3
- Durable: no

Gói ở stage `implement` phải nói rõ rằng bỏ bước `aw task start` thì máy chặn và trừ bộ đếm lỗi, đúng như nguồn ghi.

### Criteria
- Cùng gói ở trên chứa câu nêu rằng bỏ `aw task start` thì `CAP-implement-03` chặn và trừ bộ đếm lỗi; chữ chứa đúng mã `CAP-implement-03` (kiểm được bằng tìm chuỗi trong gói).

## Out of scope

| Paragraph | Reason |
|---|---|
| src:1.1 | dòng tiêu đề khuôn của bản chữ nguồn ("# Source 1"), không phải nội dung của D-172 phát hiện 7. |
| src:1.2 | dòng nhãn đoạn khuôn của bản chữ nguồn ("## P1"), không phải nội dung của D-172 phát hiện 7; nội dung thật nằm ở src:1.3. |

## No abuse cases

none — việc chỉ đổi chữ gói agent và test, không mở API, quyền hay lệnh nào mới để lạm dụng.

## Skipped stages

| Stage | Reason |
|---|---|

## Escaped defect
- Caused by earlier change: no
