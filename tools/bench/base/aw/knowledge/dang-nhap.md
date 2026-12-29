# Câu báo lỗi đăng nhập
- Kind: business-rule
- Covers: `src/app/login.py`
- From: PROJ-7

Mọi lần đăng nhập không thành nhận cùng một câu báo lỗi (`WRONG`), dù vì tên không có, sai mật khẩu hay lý do khác, để
người ngoài không dò được tên nào có thật.
