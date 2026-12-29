# SP23 — Hệ thống đang phải đúng điều gì

Trạng thái: **bản thử, đã làm trên nhánh `feat/enhance-1-7`, chờ người xem** (D-237). Không đụng `interface/`. Mã: `src/aw/living.py`, lệnh `aw spec`.

## 1. Vì sao

Mỗi việc để lại một `requirements.md`. Sau vài chục việc, không ai trả lời được “chỗ này đang phải đúng điều gì” mà không mở từng thư mục.

Các công cụ kiểu OpenSpec giữ một spec chung, mỗi thay đổi phải cập nhật nó. Có người dùng than công giữ không đáng (`https://codemyspec.com/blog/openspec-explained`; trang bị chặn ở máy này nên chỉ đọc qua trích đoạn tìm kiếm).

**Mục tiêu:** trả lời câu hỏi trên mà không ai phải giữ thêm file nào.

**Không mục tiêu:** một văn bản spec trau chuốt; tự nhận ra hai yêu cầu nói ngược nhau.

**Phản mục tiêu:** một file thứ hai nói cùng một điều, rồi lệch dần với hồ sơ.

## 2. Phương án

| | Được | Mất |
|---|---|---|
| **A. Đọc lại từ hồ sơ mỗi lần chạy (chọn)** | không có gì để giữ; không lệch được | không gộp được các yêu cầu đã đổi ý |
| B. File `docs/spec.md` engine sinh và commit | xem được trên GitHub | mỗi việc đụng cùng một file, xung đột khi merge |
| C. Agent viết và cập nhật spec chung | văn bản gọn, có gộp | thêm một thứ người phải duyệt ở mọi việc |

## 3. Lệnh

`aw spec [<file, thư mục hay chữ>] [--json]`. Đọc `docs/aw/*/` ở `HEAD`, nên việc còn ở nhánh riêng chưa được tính.

Mỗi yêu cầu lấy: lời và tiêu chí từ `requirements.md`; test từ bảng `Tests` của `change.md`; con trỏ và phán quyết từ báo cáo rà cuối. Mỗi con trỏ có một trạng thái:

| Trạng thái | Khi |
|---|---|
| `kept` | test: file còn và còn chứa tên test. Mã: đúng các dòng người rà đã xem còn nằm liền nhau trong file, ở đâu cũng được |
| `changed` | file còn, các dòng đó thì không |
| `gone` | file không còn, hay tên test không còn trong file |
| `unseen` | không đọc được bản người rà đã xem |

“Bản người rà đã xem” là file ở commit đưa báo cáo đó vào nhánh. Cách này đúng cả khi merge kiểu squash, lúc commit của lượt rà không còn.

**Không còn gì giữ** (`!`): yêu cầu có test mà mọi test đã mất, hoặc không có test và mọi mã đã mất. Yêu cầu chưa ai rà và không có con trỏ thì chỉ ghi “chưa rà”, không báo.

## 4. Thử trên repo này

22 yêu cầu từ 5 việc, chạy khoảng 1 giây. 94 con trỏ: 88 còn nguyên, 5 chỗ mã đã đổi, 1 test đã mất. Lời báo `!` duy nhất đúng: `REQ-3` của việc `2026-12-18-sua-d166-d183-backlog` bị SP10a (D-225) thay cách làm, và test của nó đã bỏ.

## 5. Để lại

- Đưa các yêu cầu dựa vào file sắp sửa vào gói `design` cho agent. Nên làm nếu bản thử có ích; cần đo gói dài thêm bao nhiêu.
- Cho việc mới ghi “thay REQ-n của việc X”, để lệnh giấu yêu cầu cũ. Cần thêm trường ở `requirements.md`.
