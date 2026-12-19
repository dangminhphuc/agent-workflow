# Task plan

## TSK-1 — Rule `CAP-plan-09` chỉ chấm bản chép hiện hành
- Serves: REQ-2
- Based on: DEC-2
- Code: `interface/stages/00-plan.md`, `interface/generated/overview.md`, `tests/engine/test_packages.py`
- Proof: `python3 -m pytest -o pythonpath=src --ignore=tests/engine/test_e2e.py --deselect=tests/engine/test_console.py --ignore=tests/engine/test_loop_deploy.py --ignore=tests/engine/test_loop_verify.py --ignore=tests/engine/test_sync.py --ignore=tests/engine/test_tasks.py --ignore=tests/engine/test_exceptions.py --ignore=tests/engine/test_loop_implement.py --ignore=tests/engine/test_target.py --ignore=tests/engine/test_loop_design.py --ignore=tests/engine/test_repro.py --junitxml=.aw/junit-5.xml`

Viết test trước (đỏ) trong `tests/engine/test_packages.py` khẳng định gói chấm stage `plan` chứa chữ rule mới của `CAP-plan-09` (chấm bản chép hiện hành, bản theo `Replaces` thay bản cũ); rồi sửa câu Rule trong `interface/stages/00-plan.md` theo DEC-2 Option A, chạy `python -m aw_compiler generate --root interface` sinh lại `interface/generated/overview.md` và `python -m aw_compiler check --root interface` phải đạt. Không đổi `CAP-plan-05` hay cơ chế chấm (DEC-2).

## TSK-2 — Lượt tái hiện base đọc lời khai HEAD; báo trước thời gian chạy
- Serves: REQ-1, REQ-9
- Based on: DEC-1
- Code: `src/aw/evidence.py`, `tests/engine/test_repro.py`
- Proof: `python3 -m pytest -o pythonpath=src tests/engine/test_loop_implement.py tests/engine/test_target.py tests/engine/test_loop_design.py tests/engine/test_repro.py --junitxml=.aw/junit-4.xml`

Viết test trước (đỏ) trong `tests/engine/test_repro.py` cho hai điều: (1) lời khai ở HEAD khai thêm lệnh test phủ file tái hiện mới mà base không có → lượt chạy trong cây base dùng danh sách lệnh của lời khai HEAD (parse từ `git show HEAD:aw/repo.md`; parse hỏng thì quay về lời khai base), khóa `base_key` cộng digest bản lời khai HEAD; (2) kết quả `aw repro` chứa câu báo trước "chạy cả bộ lệnh `test` đã khai ở điểm xuất phát, có thể mất hàng chục phút". Rồi sửa `ensure_base`/`run_tests`/`base_key` và chữ của `repro` trong `src/aw/evidence.py` tới xanh. Log lượt base ghi kèm phiên bản lời khai đã dùng; không đổi INV-017 (đã chấp nhận cả hai bản từ D-166(1)).

## TSK-3 — Chữ lý do SYNC nêu bước người từ chối work-item trước
- Serves: REQ-3
- Code: `src/aw/sync.py`, `tests/engine/test_sync.py`
- Proof: `python3 -m pytest -o pythonpath=src tests/engine/test_sync.py tests/engine/test_tasks.py tests/engine/test_exceptions.py --junitxml=.aw/junit-3.xml`

Viết test trước (đỏ) trong `tests/engine/test_sync.py` khẳng định chữ lý do SYNC (reopen entry ở `_finish`) chứa mã `aw reject work-item` và nêu thứ tự: người từ chối work-item trước, agent đặt `Base` mới và lưu, người duyệt lại; rồi sửa chữ trong `src/aw/sync.py` tới xanh.

## TSK-4 — Thông báo `Modified tests` và `Tests` dễ hiểu hơn
- Serves: REQ-4, REQ-5
- Code: `src/aw/checks/implement.py`, `tests/engine/test_checks_implement.py`
- Proof: `python3 -m pytest -o pythonpath=src --ignore=tests/engine/test_e2e.py --deselect=tests/engine/test_console.py --ignore=tests/engine/test_loop_deploy.py --ignore=tests/engine/test_loop_verify.py --ignore=tests/engine/test_sync.py --ignore=tests/engine/test_tasks.py --ignore=tests/engine/test_exceptions.py --ignore=tests/engine/test_loop_implement.py --ignore=tests/engine/test_target.py --ignore=tests/engine/test_loop_design.py --ignore=tests/engine/test_repro.py --junitxml=.aw/junit-5.xml`

Viết test trước (đỏ) trong `tests/engine/test_checks_implement.py`: (1) thông báo thiếu khai báo `Modified tests` chứa gợi ý khai theo file; (2) thông báo `Tests` in ví dụ con trỏ đúng dựng từ tên dotted trong báo cáo JUnit cuối (khi có báo cáo); rồi sửa chữ Finding trong `src/aw/checks/implement.py` tới xanh. Không đổi luật `covers()` hay khuôn con trỏ.

## TSK-5 — Thông báo kept rỗng nói rõ lý do
- Serves: REQ-6
- Code: `src/aw/keep.py`, `tests/engine/test_review.py`
- Proof: `python3 -m pytest -o pythonpath=src --ignore=tests/engine/test_e2e.py --deselect=tests/engine/test_console.py --ignore=tests/engine/test_loop_deploy.py --ignore=tests/engine/test_loop_verify.py --ignore=tests/engine/test_sync.py --ignore=tests/engine/test_tasks.py --ignore=tests/engine/test_exceptions.py --ignore=tests/engine/test_loop_implement.py --ignore=tests/engine/test_target.py --ignore=tests/engine/test_loop_design.py --ignore=tests/engine/test_repro.py --junitxml=.aw/junit-5.xml`

Viết test trước (đỏ) trong `tests/engine/test_review.py` cho kịch bản danh sách dòng được giữ rỗng: thông báo/khung nêu rõ "không có dòng nào được giữ" cùng lý do (artifact đổi hay bị từ chối); rồi sửa `src/aw/keep.py` tới xanh.

## TSK-6 — INV-013 chỉ dẫn khuôn bảng rỗng khi thấy `none`
- Serves: REQ-7
- Code: `src/aw/checks/breakdown.py`, `tests/engine/test_checks_breakdown.py`
- Proof: `python3 -m pytest -o pythonpath=src --ignore=tests/engine/test_e2e.py --deselect=tests/engine/test_console.py --ignore=tests/engine/test_loop_deploy.py --ignore=tests/engine/test_loop_verify.py --ignore=tests/engine/test_sync.py --ignore=tests/engine/test_tasks.py --ignore=tests/engine/test_exceptions.py --ignore=tests/engine/test_loop_implement.py --ignore=tests/engine/test_target.py --ignore=tests/engine/test_loop_design.py --ignore=tests/engine/test_repro.py --junitxml=.aw/junit-5.xml`

Viết test trước (đỏ) trong `tests/engine/test_checks_breakdown.py`: `## Skipped stages` ghi `none` → lời từ chối INV-013 chứa chỉ dẫn "bảng rỗng" (header giữ, không dòng); rồi sửa chữ trong `src/aw/checks/breakdown.py` tới xanh. Không nhận thêm giá trị `none` hợp lệ.

## TSK-7 — Gói bước kế nêu rõ cái gì hết hiệu lực khi cascade
- Serves: REQ-8
- Code: `src/aw/loop.py`, `src/aw/packages.py`, `tests/engine/test_loop_verify.py`
- Proof: `python3 -m pytest -o pythonpath=src tests/engine/test_loop_verify.py --junitxml=.aw/junit-2.xml`

Viết test trước (đỏ) trong `tests/engine/test_loop_verify.py`: đổi `change.md` sau khi có lượt rà → gói bước kế nêu tên artifact vừa đổi và lượt rà/stage vừa hết hiệu lực (dữ liệu đã có trong `state.reopen`/`pending`, chỉ cách đọc ra in); rồi sửa `src/aw/loop.py`/`src/aw/packages.py` tới xanh. Không đổi cách lưu trạng thái.

## TSK-8 — Lệnh test của lời khai HEAD chỉ chạy khi bản đó đã có dấu duyệt (FIND-13)
- Fixes: FIND-13
- Code: `src/aw/evidence.py`, `tests/engine/test_repro.py`
- Proof: `python3 -m pytest -o pythonpath=src tests/engine/test_loop_implement.py tests/engine/test_target.py tests/engine/test_loop_design.py tests/engine/test_repro.py --junitxml=.aw/junit-4.xml`

Viết test trước (đỏ) trong `tests/engine/test_repro.py`: sửa `aw/repo.md` ở HEAD **chưa có dấu duyệt** (không commit bản duyệt) → `_head_declaration` trả None, lượt chạy trong cây base quay về dùng lệnh của lời khai base (không thực thi lệnh của bản chưa duyệt); khi bản ở HEAD đã được duyệt (dấu duyệt commit trên nhánh việc) thì lệnh mới chạy. Rồi sửa `_head_declaration` trong `src/aw/evidence.py`: đọc bằng `declaration.load_at` với ref nhánh việc, chỉ dùng khi `unapproved_parts` rỗng; không thì None. Test hiện có của REQ-1 phải vẫn xanh (bản HEAD trong test đó có dấu qua `approve` của fixture).
