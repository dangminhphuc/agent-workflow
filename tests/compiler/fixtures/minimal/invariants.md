# Invariants

- **Rule** — điều phải đúng.
- **Checked at** — phải đúng khi kết thúc stage nào.
- **Warned from** — không bắt buộc: từ stage này trở đi, vi phạm được báo nhưng không chặn; tới stage ở Checked at thì chặn.
- **Only for** — không bắt buộc: chỉ áp cho job type nào. Không có trường này = áp cho mọi loại việc.
- **Fail example** — một ví dụ vi phạm.
- **Why** — vì sao cần.

### INV-001 — Artifact đã duyệt không bị sửa sau khi duyệt
- Rule: mọi artifact ghi Approval `yes` ở bảng Output của stage tạo ra nó có dấu duyệt khớp với nội dung hiện tại.
- Checked at: finish
- Warned from: start
- Only for: quick
- Fail example: `brief` bị sửa sau khi người duyệt xác nhận, và `finish` vẫn chạy trên bản đã sửa.
- Why: người duyệt một nội dung thì stage sau phải dùng đúng nội dung đó.
