# Design

## DEC-1 — Lọc marker bracketed-paste ở đâu
- Serves: REQ-1
- Chosen: Lọc hai chuỗi trên từng dòng trong `_typed` (`src/aw/work.py`) trước khi dòng được thêm vào danh sách. Đụng một hàm; không đổi gì ở đường lưu; nội dung khác giữ nguyên từng byte.
- Durable: no

### Problem
Chuỗi `ESC[200~` và `ESC[201~` do terminal gửi khi dán nhiều dòng lọt vào nội dung nguồn đã lưu. Cần chọn chỗ lọc: ngay trong hàm đọc lời người duyệt, hay ở đường lưu chung.

### Option A
Lọc hai chuỗi trên từng dòng trong `_typed` (`src/aw/work.py`) trước khi dòng được thêm vào danh sách. Đụng một hàm; không đổi gì ở đường lưu; nội dung khác giữ nguyên từng byte.

### Option B
Lọc hai chuỗi trong đường lưu chung (`save_person_source` ở `src/aw/store.py`), để mọi nguồn văn bản đều được lọc. Đánh đổi: đụng nhiều nơi hơn, và có thể lọc cả những chuỗi mà một nguồn không phải terminal gửi vào, trong khi phạm vi việc chỉ là lời người duyệt gõ qua `aw source add`.

## DES-1 — Lọc hai chuỗi trong `_typed`
- Serves: REQ-1

Trong `_typed`, mỗi dòng gõ vào được bỏ hai chuỗi `ESC[200~` và `ESC[201~` trước khi được thêm vào danh sách. Kiểm tiêu chí của REQ-1 bằng unit test: một test nhập dòng có marker phải thấy nội dung lưu không có marker; một test nhập không có marker phải thấy nội dung giữ nguyên từng byte. Test tái hiện lỗi được viết trước và đỏ trên mã chưa sửa.

## Existing code
- `src/aw/work.py`: hàm `_typed` (dòng 395–415) hiện không lọc chuỗi điều khiển nào. Lời khai khai `Production code: src/**`, `Sensitive code: none`.

## Knowledge
Lời khai khai `Knowledge documents: none`, nên không có tri thức bền vững nào để đối chiếu; không có điều liên quan nào bị đi ngược.

## Trust boundaries
Không áp dụng: việc có mức rủi ro `normal`, và không thêm điểm vào hay điểm kiểm quyền mới. Điểm vào của lời người duyệt là `aw source add`, nguồn `trusted`; thay đổi này chỉ bỏ hai chuỗi điều khiển khỏi nó.
