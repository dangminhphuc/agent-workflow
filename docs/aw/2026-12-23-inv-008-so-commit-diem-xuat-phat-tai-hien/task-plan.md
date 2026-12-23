# Task plan

## TSK-1 — INV-008 so commit điểm xuất phát của bản ghi tái hiện với điểm xuất phát hiện thời
- Serves: REQ-1, REQ-2, REQ-3
- Code: `src/aw/checks/implement.py`, `interface/invariants.md`, `docs/specs/SP4b2-implement.md`, `docs/specs/SP4c2-deploy-sync-comment-import.md`, `tests/engine/test_repro_base_commit.py`
- Proof: `python3 -m pytest -o pythonpath=src tests/engine/test_loop_deploy.py --junitxml=.aw/junit-1.xml tests/engine/test_repro_base_commit.py tests/engine/test_repro.py tests/engine/test_evidence.py tests/compiler/test_real_interface.py`

Test trước trong file mới `tests/engine/test_repro_base_commit.py` (loại việc `bugfix`, INV-008: test tái hiện khai bằng `aw repro`, máy chạy nó ở điểm xuất phát): (1) REQ-1 — việc `bugfix` có `reproduction.json` ghi `base.commit` là điểm xuất phát cũ, `base.status: failure`, `change` là `passed` cho phiên bản hiện tại; điểm xuất phát của việc đã đổi → `inv_008(ctx)` trả đúng một finding nói hai commit và `aw repro test:`; ở vòng lặp `aw next` trả bước `fix` với mục `evidence/reproduction.json`. (2) REQ-2 — bốn trường từ chối cũ và trường đạt khi `base.commit` trùng điểm xuất phát (đạt cả ở điểm xuất phát). (3) REQ-3 — test đọc `interface/invariants.md`, spec SP4b2 §5.7 và spec SP4c2 §5.3. Rồi sửa: trong `inv_008`, sau khi có bản ghi và trước các điều kiện cũ, so `base.commit` với `ctx.base`; lệch thì trả một finding nêu commit của bản ghi, điểm xuất phát hiện thời, và lệnh `aw repro <test của bản ghi>`; `interface/invariants.md` câu Rule của INV-008 thêm "điểm xuất phát hiện thời của việc; sau `aw sync` chạy lại `aw repro`" rồi dựng lại `overview.md` bằng `aw_compiler generate` (sản phẩm dựng, không commit); hai spec ghi thêm một câu. Không đổi thông điệp của bốn trường từ chối cũ. Cuối cùng chạy lệnh `Proof` (các file test đi qua mã đã đổi; nhóm còn lại máy chạy trước khi rời `implement`, như mọi task).

## TSK-2 — Mục D-203 có trong `docs/decisions.md`; bốn lời từ chối cũ thành bốn test riêng; bản ghi không có commit được khoá bằng test
- Fixes: FIND-13, FIND-15, FIND-17
- Code: `docs/decisions.md`, `tests/engine/test_repro_base_commit.py`
- Proof: `python3 -m pytest -o pythonpath=src tests/engine/test_loop_deploy.py --junitxml=.aw/junit-1.xml tests/engine/test_repro_base_commit.py tests/engine/test_repro.py tests/engine/test_evidence.py`

Ba sửa nhỏ, không lựa chọn kỹ thuật mới. (1) FIND-13: thêm mục `### D-203` vào `docs/decisions.md` — quyết định đứng sau thay đổi của việc này (loại việc `bugfix`, cách sửa, ghi rõ D-202 (3) viết nhầm `feature`). (2) FIND-15: test `test_the_old_refusals_keep_their_words_at_the_same_starting_point` là hàm tham số hoá bốn ca, nên con trỏ `test:` không khớp tên trong báo cáo test; đổi thành bốn test riêng không tham số (`…_without_a_record`, `…_when_the_base_did_not_fail`, `…_without_a_result_on_the_change`, `…_when_the_change_did_not_pass`), rồi lưu lại `change.md` trỏ REQ-2 tới bốn test đó. (3) FIND-17: chỉ thêm test, không đổi mã production. Hành vi mà FIND-17 nêu — bản ghi tái hiện không có `base.commit` thì INV-008 báo "không rõ" — đã nằm trong thay đổi của TSK-1 (`src/aw/checks/implement.py`, nhánh `str(was)[:12] if was else "không rõ"` của cùng một phép so `base.commit` với `ctx.base`; đọc ở commit của thay đổi, không phải ở điểm xuất phát), và FIND-18 xác nhận nó đã có trong bảng `Behaviour changes`. Test mới khoá hành vi đó để nó là có chủ ý. Cuối cùng chạy lệnh `Proof`.

## TSK-3 — Test đi đường `aw sync` thật: điểm xuất phát đổi qua sync thì INV-008 đòi chạy lại test tái hiện
- Fixes: FIND-14
- Code: `tests/engine/test_repro_base_commit.py`
- Proof: `python3 -m pytest -o pythonpath=src tests/engine/test_loop_deploy.py --junitxml=.aw/junit-1.xml tests/engine/test_repro_base_commit.py tests/engine/test_repro.py tests/engine/test_evidence.py`

Thay test vòng lặp hiện có (điểm xuất phát đổi bằng monkeypatch) bằng một test đi đúng đường đã lọt lỗi: việc `bugfix` đang ở `implement` với bản ghi tái hiện đứng ở điểm xuất phát cũ; nhánh đích đi tiếp (commit mới, đẩy lên `origin`); `aw sync` mở lại `plan`; người từ chối work-item, agent đặt `Base` mới, người duyệt lại; các artifact lưu lại; máy chạy lại lượt ở điểm xuất phát mới và lượt cuối; tới `implement` thì `aw next` trả bước `fix` với mục `evidence/reproduction.json` nói hai commit. Không đổi mã production; không lựa chọn kỹ thuật mới.
