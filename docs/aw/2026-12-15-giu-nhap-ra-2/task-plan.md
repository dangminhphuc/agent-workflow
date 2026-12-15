# Task plan

## TSK-1 — Giữ nháp soạn dỡ khi mở lại lượt rà cùng số
- Serves: REQ-1
- Based on: DEC-1
- Code: `src/aw/review.py`, tests/engine/test_review.py, tests/engine/test_review_draft.py
- Proof: python3 -m pytest -o pythonpath=src -n auto tests/engine --ignore=tests/engine/test_e2e.py --ignore=tests/engine/test_repro.py --ignore=tests/engine/test_loop_verify.py --ignore=tests/engine/test_loop_deploy.py --ignore=tests/engine/test_loop_implement.py --ignore=tests/engine/test_loop_design.py --ignore=tests/engine/test_sync.py --ignore=tests/engine/test_tasks.py --ignore=tests/engine/test_exceptions.py --ignore=tests/engine/test_target.py --junitxml=.aw/junit-1.xml

Sửa `open_round` (`src/aw/review.py`) theo DES-1: sau khi dựng entry bằng chứng, trước `save_files`, nháp
`.aw/draft/<tên>/review/<n>.md` cùng số đã có thì bỏ qua `save_files` và lời bằng chứng của lượt nêu rõ
"giữ nháp soạn dỡ có sẵn"; nháp chưa có thì ghi khung như cũ. Unit thêm ở `tests/engine/test_review.py`:
(1) nháp có sẵn giữ nguyên từng byte, lời bằng chứng nêu rõ giữ; (2) nháp chưa có thì khung được ghi như trước.
File `tests/engine/test_review_draft.py` là test tái hiện REQ-1 của INV-008 (file mới so với điểm xuất phát,
được lát `junit-1` ở điểm xuất phát phủ nên `aw repro` chạy được).
