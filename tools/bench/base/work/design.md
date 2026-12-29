# Design

## Existing code

- `src/app/*.py` — tài khoản và đăng nhập

## Knowledge

- `aw/knowledge/dang-nhap.md` — mọi lần đăng nhập không thành nhận cùng một câu báo lỗi: tài khoản đang bị khoá cũng nhận câu `WRONG`

## DEC-1 — Nơi lưu số lần sai và lúc hết khoá
- Serves: REQ-1, REQ-2
- Chosen: A
- Durable: no

### Problem
Số lần sai và lúc hết khoá phải còn giữa hai lần đăng nhập, kể cả khi dịch vụ khởi động lại.

### Option A
Hai cột mới trong bảng `accounts`: còn sau khi khởi động lại, đọc cùng dòng với mật khẩu; phải thêm cột cho bảng đã có.

### Option B
Trong bộ nhớ của tiến trình: không đụng bảng; mất khi khởi động lại, nên khoá bị gỡ sớm.

## DES-1 — Đếm và khoá
- Serves: REQ-1

Theo DEC-1, bảng `accounts` có thêm hai cột: `wrong`, số lần sai liên tiếp, mặc định 0; `until`, lúc hết khoá tính bằng giây, mặc định 0. Mở bảng cũ thì thêm hai cột còn thiếu, giá trị mặc định.
Lần đăng nhập đến trước `until` bị từ chối và không đổi cột nào, nên nhập sai lúc đang khoá không kéo dài khoá. Lần sai khác làm `wrong` tăng 1; `wrong` tới 5 thì `until` là lúc đó cộng 15 phút và `wrong` về 0.
`login` trả `WRONG` cho cả lần bị từ chối vì đang khoá.

## DES-2 — Đăng nhập đúng xoá số lần sai
- Serves: REQ-2

Lần đăng nhập đúng, không ở trong lúc khoá, đặt `wrong` về 0.
