# Design

## DEC-1 — Chỗ đặt chữ trình tự task trong gói `implement`
- Serves: REQ-1, REQ-2
- Chosen: Option A
- Durable: no

### Problem
Gói stage `implement` hiện chỉ nêu task đang mở và lệnh được chạy, không có chỗ nào nêu trọn trình tự `aw task start` → sửa → khai `## Outside plan` → `aw task done`; chữ rời rạc nằm trong `step.text` của `loop.py` nên agent dễ bỏ bước. Cần chọn chỗ đặt chữ trình tự sao cho agent luôn đọc được trước khi sửa mã, mà không đổi hành vi máy.

### Option A
Thêm mục cố định `## Trình tự một task` vào `_implement_lines` trong `src/aw/packages.py`, in ở mọi gói stage `implement` (kể cả khi chưa mở task nào), đặt trước phần "Task đang mở". Đánh đổi: gói dài thêm khoảng sáu dòng ở mọi lượt `aw next` của stage này; đổi lại trình tự luôn hiện đủ, đúng lúc, và chỉ đụng hàm dựng gói chứ không đụng luồng chạy.

### Option B
Nhét thêm chữ trình tự vào từng `step.text` ở `src/aw/loop.py` (gợi ý `aw task start` khi tới task kế, nhắc khai `## Outside plan` và `aw task done` khi task đang mở). Đánh đổi: gói gọn hơn; nhưng mỗi trạng thái chỉ thấy một phần trình tự, phải sửa nhiều nhánh của `loop.py` (đụng luồng chạy, dễ sinh lỗi loop), và trình tự vẫn thiếu ở những bước không thuộc nhánh nào.

## DES-1 — Mục trình tự bốn bước in cố định trong gói `implement`
- Serves: REQ-1

`_implement_lines` thêm mục `## Trình tự một task` với đúng bốn bước theo thứ tự nguồn ghi: (1) `aw task start TSK-n` mở task trước khi sửa; (2) sửa đúng phần `Code` của task; (3) file đổi ngoài `Code` thì khai vào bảng `## Outside plan` của `change.md`; (4) `aw task done` — engine tự commit rồi chạy `Proof`. Mục này được `work()` in ở mọi gói stage `implement`, nên REQ-1 kiểm được ở cả lúc chưa mở task và lúc đang mở task; test mới trong `tests/engine/test_loop_implement.py` khẳng định cả hai trường hợp theo khuôn test gói hiện có (`test_package_names_the_open_task_and_the_commands`).

## DES-2 — Câu hậu quả bỏ `aw task start` ngay bước 1
- Serves: REQ-2

Cùng mục trên, ngay bước (1) kèm chữ rằng bỏ bước này thì `CAP-implement-03` chặn và trừ bộ đếm lỗi; chữ chứa đúng mã `CAP-implement-03` để test tìm chuỗi được. Hậu quả không ghi thành mục riêng để agent đọc một chỗ trọn trình tự cùng hậu quả của từng bước.

## Existing code

- `src/aw/packages.py` — `_implement_lines` dựng phần riêng của stage `implement` trong gói `work()`; thêm mục trình tự ở đây.
- `src/aw/loop.py` — chữ bước hiện nhắc `aw task start`/`aw task done` rời rạc; không đổi (DEC-1 chọn Option A), chỉ đọc để đối chiếu.
- `tests/engine/test_loop_implement.py` — chỗ thêm test cho mục trình tự, cạnh test gói `implement` hiện có.

## Knowledge

none — lời khai repo khai `Knowledge documents: none`, không có tài liệu tri thức bền vững nào về mã bị đụng; thiết kế không dựa vào hay đi ngược tri thức nào.
