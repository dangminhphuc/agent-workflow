# Task plan

## TSK-1 — Lọc marker bracketed-paste trong `_typed`
- Serves: REQ-1
- Based on: DEC-1, DES-1
- Code: `src/aw/work.py`, `tests/engine/test_work.py`
- Proof: `python3 -m pytest -o pythonpath=src -n auto tests/engine --ignore=tests/engine/test_e2e.py --ignore=tests/engine/test_repro.py --ignore=tests/engine/test_loop_verify.py --ignore=tests/engine/test_loop_deploy.py --ignore=tests/engine/test_loop_implement.py --ignore=tests/engine/test_loop_design.py --ignore=tests/engine/test_sync.py --ignore=tests/engine/test_tasks.py --ignore=tests/engine/test_exceptions.py --ignore=tests/engine/test_target.py --junitxml=.aw/junit-1.xml`

Trong `_typed` (`src/aw/work.py`), bỏ hai chuỗi `ESC[200~` và `ESC[201~` khỏi mỗi dòng trước khi thêm dòng vào danh sách. Thêm vào `tests/engine/test_work.py` các unit test theo DES-1: một test nhập dòng có marker phải thấy nội dung lưu không có marker, và một test nhập không có marker phải thấy nội dung giữ nguyên từng byte. Test tái hiện lỗi được viết trước và đỏ trên mã chưa sửa.
