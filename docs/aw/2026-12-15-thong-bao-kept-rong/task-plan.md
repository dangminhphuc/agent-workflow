# Task plan

## TSK-1 — Sửa thông báo của kiểm keep khi danh sách được giữ rỗng
- Serves: REQ-1
- Based on: DES-1
- Code: `src/aw/keep.py`, tests/engine/test_keep.py
- Proof: python3 -m pytest -o pythonpath=src -n auto tests/engine --ignore=tests/engine/test_e2e.py --ignore=tests/engine/test_repro.py --ignore=tests/engine/test_loop_verify.py --ignore=tests/engine/test_loop_deploy.py --ignore=tests/engine/test_loop_implement.py --ignore=tests/engine/test_loop_design.py --ignore=tests/engine/test_sync.py --ignore=tests/engine/test_tasks.py --ignore=tests/engine/test_exceptions.py --ignore=tests/engine/test_target.py --junitxml=.aw/junit-1.xml

Sửa thông báo trong vòng kiểm các dòng `Kept from` (`src/aw/keep.py`, quanh dòng 207) theo DES-1: khi
danh sách kết luận được giữ của section đang xét rỗng, thông báo nói rõ danh sách được giữ rỗng
(không còn kết luận nào được giữ); danh sách còn kết luận thì giữ nghĩa cũ. Unit thêm ở
`tests/engine/test_keep.py`: (1) dòng ghi `Kept from` với danh sách kept rỗng → thông báo mới nêu rõ
danh sách rỗng (đỏ trước sửa, xanh sau sửa); (2) danh sách còn kết luận mà dòng lạ → thông báo cũ
nêu đúng dòng (không đổi). File test có sẵn trong lát `junit-1` của lượt base nên `aw repro` chạy được.
