# Task plan

## TSK-1 — Thêm hai cột đếm và khoá vào bảng tài khoản
- Serves: REQ-1
- Based on: DEC-1
- Code: `src/app/accounts.py`, `tests/test_accounts.py`
- Proof: python3 -m pytest -o pythonpath=src --junitxml=.aw/junit.xml tests

Theo DES-1: thêm cột `wrong` và `until`, mặc định 0, cho bảng mới và bảng đã có; hàm đọc và ghi hai cột. Chưa ai gọi các hàm này nên đăng nhập chạy như cũ. Test: bảng cũ được thêm cột, giá trị ghi rồi đọc lại được.

## TSK-2 — Đếm lần sai, khoá, và xoá số lần sai khi đăng nhập đúng
- Serves: REQ-1, REQ-2
- Based on: DEC-1
- Code: `src/app/login.py`, `tests/test_login.py`
- Proof: python3 -m pytest -o pythonpath=src --junitxml=.aw/junit.xml tests

`login` dùng các hàm của TSK-1 theo DES-1 và DES-2, nhận giờ hiện tại qua một tham số có giá trị mặc định để test không phải chờ. Test: mỗi tiêu chí của REQ-1 và REQ-2 một test.
