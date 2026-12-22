# Task plan

## TSK-1 — Cảnh báo qua cổng và commit của `aw confirm rollback` nói đúng commit merge và việc phát hành
- Serves: REQ-1, REQ-2
- Code: `src/aw/merged.py`, `src/aw/commands.py`, `tests/engine/test_merge_and_release_messages.py`, `docs/specs/SP4c2-deploy-sync-comment-import.md`
- Proof: `python3 -m pytest -o pythonpath=src tests/engine/test_loop_deploy.py --junitxml=.aw/junit-1.xml tests/engine --ignore=tests/engine/test_e2e.py --deselect=tests/engine/test_console.py`

Lệnh `Proof` là dòng test junit-1 của lời khai thêm tham số: chạy trọn bộ unit test của repo (cả file test mới, `test_merged.py`, `test_loop_deploy.py` — nơi các test của cảnh báo qua cổng và của `deploy` nằm —, và mọi file test còn lại của `tests/engine`), chỉ bỏ `test_e2e.py` và `test_console.py` như lời khai đã duyệt bỏ; nên task tự kiểm được rằng test đang có vẫn đạt sau khi xong. Bỏ lặp của pytest giữ `test_loop_deploy.py` chạy một lần.

Viết test trước trong file mới `tests/engine/test_merge_and_release_messages.py` (loại việc `bugfix`, INV-008: hai test tái hiện khai bằng `aw repro`, máy chạy chúng ở điểm xuất phát): (1) REQ-1 — sau merge fast-forward, với đầu nhánh việc đi tiếp một commit chỉ trong `docs/aw/`, `merged.find` trả `commit` là đầu nhánh việc lúc merge; trong tình huống ấy cảnh báo qua cổng nêu 12 ký tự đầu của cùng commit, trùng dòng `- Merge commit` của `delivery-result.md`. (2) REQ-2 — `aw confirm rollback` với `Release: yes` để lại commit có chủ đề `aw: người xác nhận phát hành và đường lui`; bước kế vẫn là `merge`. Kèm ba test giữ hành vi cũ (đầu nhánh việc chưa đi tiếp thì `commit` là đầu nhánh việc; `head` là `None` thì là commit đã rà; `Release: no` giữ chủ đề cũ), đạt cả ở điểm xuất phát.

Rồi sửa mã: trong `merged.find`, đường fast-forward lấy commit mới nhất trên đường first-parent của nhánh đích mà nhánh việc còn giữ trên đường first-parent của chính nó (nên nhánh việc đi tiếp bằng các commit `docs/aw/` của máy sau merge không đổi kết quả), không có thì lấy commit đã rà như cũ; trong `commands.py`, lệnh `confirm rollback` chọn chủ đề commit theo `Release` của `delivery.md`, nội dung dấu xác nhận không đổi; docstring của `merged.find` và câu (0) của spec SP4c2 §5.2.2 nói thêm trường hợp nhánh đi tiếp. Cuối cùng chạy lệnh `Proof`.
