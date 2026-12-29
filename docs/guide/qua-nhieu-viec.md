# Nhìn lại nhiều việc

Các lệnh ở trang này chỉ đọc hồ sơ đã commit trong `docs/aw/`. Chúng không sửa gì, và không cổng nào dựa vào chúng. Chạy ở checkout chính.

## Bạn hay quyết thế nào

```text
python3 aw/aw.py lessons
```

Lệnh in ba phần:

- **Lựa chọn của bạn:** với mỗi loại phát hiện nên sửa, bạn đã chọn sửa hay bỏ qua bao nhiêu lần, ở mấy việc. Loại nào bạn chọn từ 5 lần, ở từ 3 việc, và gần như luôn giống nhau thì có kèm một luật đề xuất.
- **Bạn từ chối vì:** nguyên văn lý do, các lời gần giống nhau gom làm một.
- **Bạn trả lời khác giả định:** những điều agent đã đoán sai.

Không luật nào tự có hiệu lực. Muốn đặt một ràng buộc cho các việc sau (ví dụ “không thêm thư viện mới”):

1. Viết nó vào một file của repo, ví dụ `docs/rang-buoc.md`.
2. Nêu file đó ở bảng `## Stage documents` của `aw/repo.md`, mỗi stage cần đọc một dòng.
3. Chạy `python3 aw/aw.py approve declaration`, rồi đẩy nhánh đích lên.

Từ việc sau, gói của stage đó nêu file này cho agent. Đây là lời dặn, không phải luật máy kiểm.

Nếu bạn luôn bỏ qua một loại phát hiện thì hỏi trước: loại đó có đáng nêu không? Sửa chỗ sinh ra nó (ví dụ cấu hình của công cụ quét) thường tốt hơn là đặt luật bỏ qua.
