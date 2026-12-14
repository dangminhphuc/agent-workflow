---
description: Tạo việc mới bằng aw start rồi dặn mở phiên agent ở worktree của nó
argument-hint: <YYYY-MM-DD-tên-ngắn> --target <nhánh>
---

Chạy `python3 aw/aw.py start $ARGUMENTS` ở thư mục này.

Khi nó xong, in đúng một câu: “Mở phiên agent mới ở `<worktree>` rồi gõ `/aw-next`.” (thay `<worktree>` bằng đường dẫn
nó in). Rồi dừng: hook của worktree chỉ nạp lúc một phiên bắt đầu, nên không làm tiếp việc ở phiên này.
