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

Không luật nào tự có hiệu lực. Muốn đặt một luật, gõ `/aw-rule <dòng>` ở phiên của một việc ([Đặt luật](claude-code.md#đặt-luật)), hay chạy ở terminal:

```text
python3 aw/aw.py rule                                          các luật đang có
python3 aw/aw.py rule add "ràng buộc: không thêm thư viện mới"
python3 aw/aw.py rule drop 1
```

Luật có hiệu lực ngay ở mọi việc của repo. Riêng uỷ quyền chỉ có hiệu lực ở một việc, nên phải đặt trong worktree của việc đó.

Nếu bạn luôn bỏ qua một loại phát hiện thì hỏi trước: loại đó có đáng nêu không? Sửa chỗ sinh ra nó (ví dụ cấu hình của công cụ quét) thường tốt hơn là đặt luật bỏ qua.

## Hệ thống đang phải đúng điều gì

```text
python3 aw/aw.py spec
python3 aw/aw.py spec src/thanh-toan
```

Lệnh đầu liệt kê mọi yêu cầu của các việc đã có trong nhánh đang đứng, mỗi yêu cầu một dòng, kèm số test giữ nó. Lệnh sau chỉ in những yêu cầu dựa vào một file hay thư mục (hay có một chữ bạn gõ), đủ lời và tiêu chí. Dùng nó trước khi sửa một chỗ lạ.

| Lệnh in | Nghĩa |
|---|---|
| dòng bắt đầu bằng `!` | không còn gì giữ yêu cầu: mọi test của nó đã mất, hay nó không có test và mã của nó đã mất |
| `N chỗ mã đã đổi sau lượt rà` | mã mà người rà từng xem nay đã khác; chỉ dời lên xuống thì không tính |
| `chưa rà`, `lượt rà cuối: …` | chưa có lượt rà nào nói yêu cầu này đạt |

Gặp dòng `!` thì tự hỏi yêu cầu đó còn đúng không. Còn đúng thì mở việc thêm lại test. Đã có việc sau đổi ý thì không phải làm gì.

Không có file nào phải cập nhật bằng tay: danh sách được đọc lại từ hồ sơ mỗi lần chạy. Lệnh không biết hai yêu cầu nói ngược nhau; khi in đủ lời, yêu cầu của việc mới nằm dưới.
