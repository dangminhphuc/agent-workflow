# Design

## DEC-1 — Cách cho `deploy` và `operate` chạy khi cổng lời khai đóng vì khác phiên bản engine
- Serves: REQ-1, REQ-2, REQ-4
- Chosen: A
- Durable: no

### Problem
Sau khi người merge việc `Release: yes` rồi bump phiên bản engine ở nhánh đích, `Engine` ở điểm xuất phát của việc kể tên phiên bản cũ. Engine đang chạy là bản mới nên `parse_declaration` từ chối, `ctx.declaration` là `None`, và `_stage` trả cổng `declaration` ở stage đầu cho mọi stage. `deploy` chưa kịp ghi kết quả merge hay hỏi kết quả phát hành (D-185 phát hiện 1 và 3). Cần chọn cách cho `deploy` và `operate` chạy tiếp trong đúng tình huống đó, mà không nới cổng cho việc chưa nằm trên đích.

### Option A
Khi cổng đóng, đọc lại lời khai ở điểm xuất phát với một cờ không kiểm phiên bản engine. Nếu đọc được, mọi phần đã duyệt, và máy nhận ra merge của lượt rà đã duyệt trên nhánh đích, thì vòng chạy đi tiếp chỉ hai stage `deploy` và `operate` với lời khai đó, kèm cảnh báo nói lý do. Đánh đổi: thêm một đường đọc lời khai không kiểm engine, dùng ở đúng một chỗ, có test giữ cổng cho mọi trường hợp khác; hai lệnh còn chạy (`release`, `signals`) lấy từ bản lời khai đã duyệt ở điểm xuất phát. `aw sync` trên một việc đã merge vẫn để backlog (D-186): phương án này không xử lý trường hợp đó.

### Option B
Không đổi engine; viết tài liệu hướng dẫn: sau khi bump, chạy các lệnh còn lại của việc bằng `.pyz` của đúng phiên bản được ghim (tải từ GitHub Release của bản đó, kiểm sha256) cho tới `done`. Đánh đổi: không đổi mã, cổng giữ nguyên; nhưng mỗi lần phát hành người phải nhớ và làm đúng, bản `.pyz` cũ phải còn lấy được, và lần D-185 đã mất hơn ba giờ vì không ai biết đường này.

### Option C
Bỏ kiểm phiên bản engine khỏi cổng: `parse_declaration` chỉ còn kiểm dấu duyệt từng phần. Đánh đổi: ít mã nhất; nhưng mất bảo đảm "chạy đúng bản đã ghim" cho cả việc đang làm ở mọi stage, rộng hơn nhu cầu, và đổi hành vi của mọi repo dùng engine.

## DES-1 — Đọc lời khai ở điểm xuất phát không kiểm phiên bản engine (`REQ-1`, `REQ-4`)
- Serves: REQ-1, REQ-4

`src/aw/declaration.py`: `parse_declaration`, `_checked` và `load_at` nhận tham số `check_engine` (mặc định `True`). Khi `False`: không so `Engine` với phiên bản đang chạy và không gọi `enginepin.check_pin`; mọi kiểm khác giữ nguyên (khuôn, ký tự, secret, chữ ký), và `unapproved` vẫn tính phần chưa duyệt như cũ. Test mới trong `tests/engine/test_declaration.py`: bản khai phiên bản khác đọc được khi `check_engine=False` và vẫn `Refused` khi `True`; bản sai khuôn hay có secret vẫn bị từ chối ở cả hai.

## DES-2 — Đi tiếp sau merge khi cổng chỉ đóng vì khác bản engine (`REQ-1`, `REQ-2`, `REQ-3`, `REQ-4`)
- Serves: REQ-1, REQ-2, REQ-3, REQ-4

`src/aw/checks/__init__.py`, `build`: tách cách dựng `refs` thành một hàm. Khi `load_at` (có kiểm engine) từ chối và vấn đề duy nhất là ở `declaration` (không ở `base` hay `approvals`), `build` đọc lại lời khai ở điểm xuất phát theo DES-1. Đi tiếp chỉ khi: đọc được và `unapproved_parts` rỗng; `review.approved(ctx)` có lượt rà đã duyệt; phiên bản thay đổi ở đầu nhánh việc còn là bản đã rà (nhánh việc đã `aw sync` sau merge thì không đi tiếp, về đường cũ của D-183); và `merged.find` (gọi với cùng tham số như `_deploy_gate`, trên đầu nhánh đích đang có ở repo, không fetch) trả kết quả. Khi đó `ctx.declaration` là bản vừa đọc và ngữ cảnh ghi lý do đi tiếp (`past_gate`); không thoả một điều nào thì giữ nguyên (`ctx.declaration` là `None`, vấn đề ở `problems`). Đọc ở `build` để mọi lần dựng lại ngữ cảnh, kể cả `run.factory()` trong `_deploy_gate` và `_operate_before`, đều có lời khai. `src/aw/loop.py`, `_stepped`: khi cổng đóng, gọi `target.refresh(ctx, fetch=act)` rồi dựng lại ngữ cảnh để thấy merge vừa đẩy lên; ngữ cảnh có `past_gate` thì vòng stage chỉ còn `deploy` và `operate`, và cảnh báo của bước trả ra (kể cả `done`) là lý do đó theo REQ-3. Test mới trong `tests/engine/test_loop_deploy.py` và `tests/engine/test_loop_operate.py` theo tiêu chí REQ-1, REQ-2, REQ-3, REQ-4.

## DES-3 — Tài liệu nói đúng hành vi mới và hiện trạng (`REQ-5`, `REQ-6`)
- Serves: REQ-5, REQ-6

(a) `docs/specs/SP3c-repo.md` §5.5 thêm một gạch: khi thay đổi của việc đã nằm trên nhánh đích và cổng chỉ đóng vì khác phiên bản hay sha256 của engine, `deploy` và `operate` vẫn chạy bằng lời khai đã duyệt ở điểm xuất phát, và không stage nào trước `deploy` chạy lại. (b) `docs/specs/SP4d4-release.md` §5 thêm một câu nêu cùng ngoại lệ đó. (c) `docs/specs/SP4b2-implement.md` §5.4: dòng khóa dùng thêm digest của bản lời khai ở đầu nhánh việc, và nói lượt chạy trong cây base dùng lệnh `test` của bản đó (D-184). (d) Docstring của `tools/signals/prometheus.py`: thay câu "Not run against a real Prometheus yet (D-179)." bằng câu đã chạy trên Prometheus thật v3.17.0 ngày 2026-12-19, trả `aw-signals/1` (D-185). Test mới trong `tests/engine/test_docs.py` đọc ba mục spec và docstring đó.

## Existing code

- `src/aw/loop.py` — `_stepped`, `_stage`, `_deploy_gate`: chỗ sửa cho DES-2.
- `src/aw/declaration.py` — `parse_declaration`, `_checked`, `load_at`: chỗ sửa cho DES-1.
- `src/aw/checks/__init__.py` — `build` dựng `refs` rồi gọi `load_at`: chỗ sửa cho DES-2.
- `src/aw/target.py` — `refresh`: đọc cho DES-2.
- `src/aw/merged.py` — `find`: đọc cho DES-2.
- `tests/engine/test_declaration.py` — test của DES-1.
- `tests/engine/test_loop_deploy.py` — test của DES-2 cho REQ-1, REQ-3, REQ-4.
- `tests/engine/test_loop_operate.py` — test của DES-2 cho REQ-2.
- `docs/specs/SP3c-repo.md` — §5.5: chỗ sửa cho DES-3.
- `docs/specs/SP4d4-release.md` — §5: chỗ sửa cho DES-3.
- `docs/specs/SP4b2-implement.md` — §5.4: chỗ sửa cho DES-3.
- `tools/signals/prometheus.py` — docstring: chỗ sửa cho DES-3.

## Knowledge

none — lời khai repo khai `Knowledge documents: none`, không có tài liệu tri thức bền vững nào về phần mã bị đụng; thiết kế không dựa vào hay đi ngược tri thức nào.

## Trust boundaries

none — việc mức `normal`; không mở đường vào hay dữ liệu mới: hai lệnh còn chạy sau merge (`release`, `signals`) là lệnh đã khai và đã duyệt ở điểm xuất phát.
