# Task plan

## TSK-1 — Đọc lời khai ở điểm xuất phát không kiểm phiên bản engine
- Serves: REQ-1, REQ-4
- Based on: DEC-1
- Code: `src/aw/declaration.py`, `tests/engine/test_declaration.py`
- Proof: `python3 -m pytest -o pythonpath=src --ignore=tests/engine/test_e2e.py --deselect=tests/engine/test_console.py --ignore=tests/engine/test_loop_deploy.py --ignore=tests/engine/test_loop_verify.py --ignore=tests/engine/test_sync.py --ignore=tests/engine/test_tasks.py --ignore=tests/engine/test_exceptions.py --ignore=tests/engine/test_loop_implement.py --ignore=tests/engine/test_target.py --ignore=tests/engine/test_loop_design.py --ignore=tests/engine/test_repro.py --junitxml=.aw/junit-5.xml`

Viết test trước (đỏ) trong `tests/engine/test_declaration.py`: (1) bản khai phiên bản engine khác đọc được khi `check_engine=False` (không `Refused`, không problem) và vẫn `Refused` khi gọi mặc định; (2) với `check_engine=False`, bản sai khuôn và bản có secret vẫn bị từ chối như cũ; (3) `load_at(..., check_engine=False)` trả `Loaded` và vẫn liệt kê phần chưa duyệt ở `unapproved_parts`. Rồi thêm tham số `check_engine: bool = True` vào `parse_declaration`, `_checked`, `load_at` trong `src/aw/declaration.py`: khi `False` thì không so `Engine` với phiên bản đang chạy và không gọi `enginepin.check_pin`; mọi kiểm khác giữ nguyên theo DES-1. Hai test hiện có `test_other_engine_version_is_refused` và `test_newest_approved_version_unusable_is_not_replaced_by_an_older_one` phải vẫn đạt mà không sửa.

## TSK-2 — Vòng chạy đi tiếp ở `deploy` và `operate` khi việc đã nằm trên đích
- Serves: REQ-1, REQ-3, REQ-4
- Based on: DEC-1
- Code: `src/aw/checks/__init__.py`, `src/aw/loop.py`, `tests/engine/test_loop_deploy.py`
- Proof: `python3 -m pytest -o pythonpath=src tests/engine/test_loop_deploy.py --junitxml=.aw/junit-1.xml`

Viết test trước (đỏ) trong `tests/engine/test_loop_deploy.py`, giả engine khác phiên bản bằng `monkeypatch` đổi `declaration.__version__` sau khi merge: (1) REQ-1 — ở cổng merge với `Release: no`, merge ff đã lên đích, `aw next` trả `operate`/`done` và `aw-records` có `delivery-result.md` ghi `- Detected: fast-forward`; (2) REQ-3 — cảnh báo của bước chứa cả hai chuỗi phiên bản, mã commit merge, chữ `deploy` và chữ `operate`; (3) REQ-4 — chưa merge thì bước `human` với mục `declaration` ở `plan` (đạt cả ở điểm xuất phát); (4) REQ-4 — lời khai ở điểm xuất phát có phần chưa duyệt (đã merge) thì như (3), và test đỏ khi máy bỏ kiểm `unapproved_parts` ở đường đọc mới; (5) giữ điều kiện của DES-2 — đã merge rồi `aw sync` thì cổng `declaration` như cũ. Rồi sửa mã theo DES-2: `src/aw/checks/__init__.py` — hàm dựng `refs` dùng chung, trường `past_gate` của ngữ cảnh, và phép đọc lại không kiểm engine khi `load_at` từ chối: chỉ nhận khi `unapproved_parts` rỗng, có lượt rà đã duyệt, phiên bản thay đổi ở đầu nhánh việc còn là bản đã rà, và `merged.find` nhận ra merge; trước khi gọi `merged.find` máy kiểm rẻ bằng quan hệ tổ tiên và tập đường dẫn để việc chưa merge không phải đi đường đầy đủ, và nhớ kết quả theo điểm xuất phát, hai đầu nhánh và các bản ghi duyệt. `src/aw/loop.py` `_stepped` — khi cổng đóng thì `target.refresh(ctx, fetch=act)` rồi dựng lại ngữ cảnh; ngữ cảnh có `past_gate` thì vòng stage chỉ còn `deploy` và `operate`, và cảnh báo là lý do đó, gắn vào mọi bước kể cả `done`.

## TSK-3 — `operate` chạy tiếp với `Release: yes` khi việc đã nằm trên đích
- Serves: REQ-2
- Based on: DEC-1
- Code: `tests/engine/test_loop_operate.py`
- Proof: `python3 -m pytest -o pythonpath=src --ignore=tests/engine/test_e2e.py --deselect=tests/engine/test_console.py --ignore=tests/engine/test_loop_deploy.py --ignore=tests/engine/test_loop_verify.py --ignore=tests/engine/test_sync.py --ignore=tests/engine/test_tasks.py --ignore=tests/engine/test_exceptions.py --ignore=tests/engine/test_loop_implement.py --ignore=tests/engine/test_target.py --ignore=tests/engine/test_loop_design.py --ignore=tests/engine/test_repro.py --junitxml=.aw/junit-5.xml`

Viết test trong `tests/engine/test_loop_operate.py` theo `test_the_whole_run_to_the_end_of_the_window`: việc có `Release: yes`, merge ff đã lên đích, engine khác phiên bản. Sau `aw next`: `delivery-result.md` có dòng `- Released version: 1.2.0` và bước kế thuộc `operate` (chờ `operational-feedback`), không phải cổng `declaration`. Rồi người đặt `Window`, hệ thống giám sát báo một tín hiệu, agent lưu mục, người quyết mục, đồng hồ qua hết khoảng theo dõi: `aw next` trả `done`. Test bọc `runner.execute` để ghi lại mọi lệnh máy chạy và khẳng định chỉ có `release` và `signals`. Test đỏ khi bỏ phần sửa của TSK-2, nên đứng sau TSK-2.

## TSK-4 — Tài liệu nói đúng hành vi mới và hiện trạng
- Serves: REQ-5, REQ-6
- Based on: DEC-1
- Code: `docs/specs/SP3c-repo.md`, `docs/specs/SP4d4-release.md`, `docs/specs/SP4b2-implement.md`, `tools/signals/prometheus.py`, `tests/engine/test_docs.py`
- Proof: `python3 -m pytest -o pythonpath=src --ignore=tests/engine/test_e2e.py --deselect=tests/engine/test_console.py --ignore=tests/engine/test_loop_deploy.py --ignore=tests/engine/test_loop_verify.py --ignore=tests/engine/test_sync.py --ignore=tests/engine/test_tasks.py --ignore=tests/engine/test_exceptions.py --ignore=tests/engine/test_loop_implement.py --ignore=tests/engine/test_target.py --ignore=tests/engine/test_loop_design.py --ignore=tests/engine/test_repro.py --junitxml=.aw/junit-5.xml`

Viết test trước (đỏ) trong `tests/engine/test_docs.py` (file mới, đọc file của repo theo đường dẫn tương đối so với file test): (1) mục §5.5 của `SP3c-repo.md` và mục §5 của `SP4d4-release.md` mỗi mục có một câu chứa cùng lúc cụm "đã nằm trên nhánh đích", chữ `deploy` và chữ `operate`; (2) mục §5.4 của `SP4b2-implement.md` có một câu chứa cùng lúc cụm "đầu nhánh việc" và chữ "khóa"; (3) docstring của `tools/signals/prometheus.py` (nạp mô-đun như `test_signals_tools.load`) không còn chứa "Not run against a real Prometheus" và chứa "D-185". Rồi sửa bốn file theo DES-3: thêm gạch ngoại lệ ở §5.5 và một câu ở §5, sửa dòng khóa dùng lại ở §5.4, thay câu docstring cũ.

## TSK-5 — Lý do đi tiếp nói đúng lý do đóng cổng, phép nhận merge khớp `deploy`, test của REQ-1 khẳng định hai phiên bản (FIND-13, FIND-14, FIND-15)
- Serves: REQ-1, REQ-3
- Fixes: FIND-13, FIND-14, FIND-15
- Based on: DEC-1
- Code: `src/aw/checks/__init__.py`, `src/aw/enginepin.py`, `tests/engine/test_loop_deploy.py`
- Proof: `python3 -m pytest -o pythonpath=src tests/engine/test_loop_deploy.py --junitxml=.aw/junit-1.xml`

Viết test trước (đỏ) rồi sửa, trọn trong `tests/engine/test_loop_deploy.py` (nhóm lệnh `junit-1`, đúng lệnh `Proof` của task, nên task kiểm được trọn trước khi kết thúc):
(1) FIND-13 — `_engine_moved_on` trả về phiên bản vẫn được khai ở điểm xuất phát (bản thật của fixture); test của REQ-1 khẳng định cả hai phiên bản, mỗi cái một phía của câu: `khai engine <bản khai>, khác bản đang chạy <bản chạy>`. Đỏ khi thông báo in cùng một chuỗi hai lần. (Phần ở test `operate` thuộc TSK-7.)
(2) FIND-14 — `enginepin.check_pin` từ chối bằng lớp riêng `PinDiffers` (con của `Refused`, cùng lời); `build()` truyền `isinstance(e, PinDiffers)` vào `_past_gate`; `_gate_closed_because` viết lý do: cổng đóng vì mã băm thì nói mã băm, không đổ cho phiên bản. Test mới đi qua `check_pin` thật: giả `running_sha256` trả mã băm khác mã ghim ở mọi lần đọc có kiểm engine (như test có sẵn của `enginepin`) → cổng đóng vì pin, `aw next` vẫn tới `operate`/`done`, cảnh báo nói "mã băm khác mã băm" và không chứa "khác bản đang chạy". Đỏ khi `check_pin` ném `Refused` thường.
(3) FIND-15 — thay phép kiểm rẻ sai ở `_merge_on_target` bằng phép kiểm đúng: chỉ không hỏi `merged.find` khi không thể có merge nào — commit đã rà không là tổ tiên của đích, và một file của thay đổi (mà đích không giữ nội dung đã đổi) không commit nào của đích từ điểm xuất phát đụng tới (`git.history`). Việc chưa merge vẫn chỉ mất bốn lệnh git, không duyệt lịch sử đích (đo trên repo thử 200 commit ở đích: 52 ms, so với 1842 ms nếu luôn hỏi; hook `aw guard` dựng ngữ cảnh ở mỗi lệnh của agent). Test mới: (a) việc chưa merge → `merged.find` không được gọi; (b) squash merge rồi đích trả một file về như ở điểm xuất phát → vẫn nhận merge kiểu `content`, như `deploy`.

## TSK-6 — Spec nói đúng ngoại lệ sau merge và khóa `warnings` của `next --json` (FIND-16, FIND-17)
- Serves: REQ-5
- Fixes: FIND-16, FIND-17
- Based on: DEC-1, DEC-2
- Code: `docs/specs/SP3c-repo.md`, `docs/specs/SP4d4-release.md`, `docs/specs/SP4a-core.md`, `tests/engine/test_docs.py`
- Proof: `python3 -m pytest -o pythonpath=src --ignore=tests/engine/test_e2e.py --deselect=tests/engine/test_console.py --ignore=tests/engine/test_loop_deploy.py --ignore=tests/engine/test_loop_verify.py --ignore=tests/engine/test_sync.py --ignore=tests/engine/test_tasks.py --ignore=tests/engine/test_exceptions.py --ignore=tests/engine/test_loop_implement.py --ignore=tests/engine/test_target.py --ignore=tests/engine/test_loop_design.py --ignore=tests/engine/test_repro.py --junitxml=.aw/junit-5.xml`

Viết test trước (đỏ) trong `tests/engine/test_docs.py` rồi sửa spec:
(1) FIND-16 — mục **Engine** của SP3c §5.6 thêm nửa câu: trừ việc đã merge, việc đó đi tiếp bằng engine mới ở `deploy` và `operate` (ngoại lệ ở §5.5). Test: khối chứa "giữ engine cũ" phải chứa "§5.5".
(2) FIND-17 — phản mục tiêu của SP4d4 §2 nêu ngoại lệ sau merge ở §5 (D-185). Test: khối chứa "sha256 không khớp" phải chứa "D-185" và "§5".
(3) Đi kèm FIND-18 (DES-4 của DEC-2) — SP4a §5.2 ghi `next` có thêm `warnings`. Test: khối chứa "`--json` cho `next`" phải chứa "`warnings`".
## TSK-7 — Bản JSON của `next` mang cảnh báo; test `operate` khẳng định hai phiên bản (FIND-13, FIND-18)
- Serves: REQ-2, REQ-3
- Fixes: FIND-13, FIND-18
- Based on: DEC-1, DEC-2
- Code: `src/aw/packages.py`, `tests/engine/test_loop.py`, `tests/engine/test_loop_operate.py`
- Proof: `python3 -m pytest -o pythonpath=src --ignore=tests/engine/test_e2e.py --deselect=tests/engine/test_console.py --ignore=tests/engine/test_loop_deploy.py --ignore=tests/engine/test_loop_verify.py --ignore=tests/engine/test_sync.py --ignore=tests/engine/test_tasks.py --ignore=tests/engine/test_exceptions.py --ignore=tests/engine/test_loop_implement.py --ignore=tests/engine/test_target.py --ignore=tests/engine/test_loop_design.py --ignore=tests/engine/test_repro.py --junitxml=.aw/junit-5.xml`

Mọi file của task đều thuộc nhóm lệnh `junit-5`, đúng lệnh `Proof`, nên task kiểm được trọn trước khi kết thúc (lượt chấm `breakdown-6`):
(1) FIND-18 — theo DEC-2 (phương án A) và DES-4: `packages.as_json` thêm khóa `warnings`; `test_next_json_shape` của `tests/engine/test_loop.py` cập nhật trong cùng task: `next --json` có `warnings`, `status --json` giữ năm khóa chung.
(2) Test của REQ-2 ở `tests/engine/test_loop_operate.py` (việc đã merge, `Release: yes`, engine khác phiên bản) khẳng định hai điều: cảnh báo của bước chứa cả hai phiên bản, mỗi cái một phía của câu `khai engine <bản khai>, khác bản đang chạy <bản chạy>` (phần FIND-13 ở test `operate`); và `aw next --json` trả `warnings` chứa lý do đi tiếp. Đỏ khi bản JSON không có `warnings` hay thông báo in cùng một chuỗi hai lần.
