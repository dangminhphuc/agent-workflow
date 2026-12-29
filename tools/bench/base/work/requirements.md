# Requirements
- Proposed risk: normal
- Risk reason: chỉ đổi luồng đăng nhập, không đụng mã khai là nhạy cảm
- Risk: none

## REQ-1 — Khoá 15 phút sau 5 lần sai liên tiếp
- Sources: src:1.1, Q-1, Q-2
- Durable: no

Tài khoản nhập sai mật khẩu 5 lần liên tiếp bị khoá 15 phút, tính từ lần sai thứ 5; nhập sai trong lúc đang bị khoá không kéo dài thời gian khoá. Hết khoá thì đếm lại từ đầu.

### Criteria
- sai 5 lần liên tiếp, rồi nhập đúng mật khẩu trong 15 phút kể từ lần sai thứ 5: không vào được, và nhận đúng câu báo lỗi của lần sai mật khẩu
- sai 5 lần liên tiếp, nhập sai thêm một lần ở phút thứ 10, rồi nhập đúng ở phút thứ 16: vào được
- sai 4 lần liên tiếp, rồi nhập đúng: vào được
- nhập đúng khi vừa tròn 15 phút kể từ lần sai thứ 5: vào được
- hết khoá rồi sai thêm 4 lần liên tiếp, rồi nhập đúng: vào được

## REQ-2 — Đăng nhập đúng đưa số lần sai về 0
- Sources: src:1.2
- Durable: no

Một lần đăng nhập đúng xoá số lần sai đã đếm của tài khoản đó.

### Criteria
- sai 4 lần, đúng 1 lần, sai 4 lần, rồi nhập đúng: vào được

## Out of scope

| Paragraph | Reason |
|---|---|
| src:1.3 | chính ticket ghi để đợt sau |

## No abuse cases

none

## Skipped stages

| Stage | Reason |
|---|---|
