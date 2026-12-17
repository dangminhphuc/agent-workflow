# Task plan

## TSK-1 — Gói `implement` nêu trình tự `aw task start`/`done`
- Serves: REQ-1, REQ-2
- Based on: DEC-1
- Code: `src/aw/packages.py`, `tests/engine/test_loop_implement.py`
- Proof: `python3 -m pytest -o pythonpath=src tests/engine/test_loop_implement.py tests/engine/test_target.py tests/engine/test_loop_design.py tests/engine/test_repro.py --junitxml=.aw/junit-4.xml`

Viết test trước (đỏ) trong `tests/engine/test_loop_implement.py` khẳng định gói stage `implement` có mục `## Trình tự một task` với bốn bước đúng thứ tự (`aw task start TSK-n`; sửa phần `Code`; khai file ngoài `Code` ở bảng `## Outside plan` của `change.md`; `aw task done` — engine tự commit rồi chạy `Proof`) kèm câu hậu quả chứa mã `CAP-implement-03`, ở cả hai trường hợp chưa mở task và đang mở task; rồi thêm mục đó vào `_implement_lines` trong `src/aw/packages.py`, chạy test tới xanh. Không đổi `src/aw/loop.py` (DEC-1 chọn Option A).
