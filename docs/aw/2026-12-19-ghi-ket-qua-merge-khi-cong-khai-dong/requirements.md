# Requirements
- Proposed risk: normal
- Risk reason: đổi đường đi của vòng chạy sau merge (deploy, operate chạy tiếp khi cổng lời khai chỉ đóng vì khác phiên bản engine) và thêm một cách đọc lời khai không kiểm phiên bản engine, chỉ dùng khi thay đổi của việc đã nằm trên nhánh đích; không đụng `Sensitive code` (lời khai repo là `none`), không mở API, quyền hay lệnh mới.
- Risk: none

## REQ-1 — Việc đã nằm trên đích thì `deploy` ghi được kết quả merge dù cổng lời khai đóng vì khác phiên bản engine
- Sources: src:1.3
- Durable: no

Khi lượt rà đã được duyệt của việc đã nằm trên nhánh đích (máy nhận ra như `deploy` vẫn nhận: merge ff, merge commit, hay khớp nội dung), mọi điều kiện khác của `deploy` đã đạt, và cổng lời khai chỉ đóng vì `Engine` ở điểm xuất phát khai phiên bản khác phiên bản engine đang chạy, thì `aw next` không dừng ở cổng `declaration` của `plan`: máy ghi kết quả merge lên `aw-records` như khi cổng mở, và với `Release: no` việc xong.

### Criteria
- Có unit test trong `tests/engine/test_loop_deploy.py`: việc ở cổng merge với `Release: no`, merge ff đã lên đích, engine đang chạy khác phiên bản với `Engine` ở điểm xuất phát → `aw next` trả `step: done`, và `aw-records` có `delivery-result.md` ghi `- Detected: fast-forward`.
- Test đó đỏ khi revert sửa đổi.

## REQ-2 — Cùng tình huống, `Release: yes` hỏi được kết quả phát hành và `operate` lấy được tín hiệu
- Sources: src:1.3
- Durable: no

Trong tình huống của REQ-1 với `Release: yes`, sau khi merge máy hỏi lệnh `release` đã khai ở điểm xuất phát để lấy kết quả phát hành, rồi `operate` lấy tín hiệu bằng lệnh `signals` đã khai ở điểm xuất phát; việc đi tới `done` sau khi hết khoảng theo dõi mà không cần `aw sync`. Chỉ hai lệnh đó được chạy trong lượt này: không lệnh `test`, `e2e`, quét nào của dự án chạy, và không stage nào trước `deploy` chạy lại.

### Criteria
- Có unit test: cùng tình huống với `Release: yes`, lệnh `release` khai báo trả `success` → sau `aw next`, `delivery-result.md` có dòng `- Released version:` khác `none`, và bước kế thuộc stage `operate` (chờ `operational-feedback` hoặc `Window`), không phải cổng `declaration`.
- Trong test đó: người đặt `Window`, hệ thống giám sát báo một tín hiệu, agent lưu mục và người quyết mục đó, đồng hồ đã qua hết khoảng theo dõi → `aw next` trả `step: done`.
- Trong lượt đó, máy không chạy lệnh `test` hay `e2e` nào đã khai: test ghi lại mọi lệnh máy chạy và chỉ thấy `release` và `signals`.
- Test đó đỏ khi revert sửa đổi.

## REQ-3 — Bước máy trả ra nói rõ vì sao đi tiếp qua cổng
- Sources: src:1.3
- Durable: no

Mỗi bước `aw next` trả ra trong lượt đi tiếp theo REQ-1 và REQ-2 có cảnh báo nêu: cổng lời khai đóng vì `Engine` ở điểm xuất phát khai phiên bản khác phiên bản engine đang chạy (ghi cả hai phiên bản); thay đổi của việc đã nằm trên nhánh đích (ghi commit merge và cách nhận ra); máy chỉ chạy `deploy` và `operate` bằng lời khai đã duyệt ở điểm xuất phát.

### Criteria
- Có unit test: cảnh báo của bước chứa cả hai chuỗi phiên bản, mã commit merge, tên `deploy` và tên `operate`.
- Test đó đỏ khi revert sửa đổi.

## REQ-4 — Cổng giữ nguyên khi việc chưa nằm trên đích, hay lời khai ở điểm xuất phát không dùng được
- Sources: src:1.3, src:1.4
- Durable: no

Máy chỉ đi tiếp theo REQ-1 khi nhận ra merge của lượt rà đã duyệt trên đích, và lời khai ở điểm xuất phát đọc được với mọi phần đã được người duyệt. Nếu không nhận ra merge, hoặc lời khai ở điểm xuất phát sai khuôn, có secret, còn phần chưa duyệt, hay không đọc được vì lý do khác ngoài phiên bản engine, thì `aw next` giữ hành vi cũ: bước `human` với mục `declaration` ở stage đầu chưa xong. Luật `release_status.py` và luật duyệt lời khai không đổi.

### Criteria
- Có unit test: cùng tình huống REQ-1 nhưng đích chưa chứa thay đổi → bước `human`, mục `declaration`, stage `plan`. Test này giữ hành vi cũ nên đạt cả ở điểm xuất phát.
- Có unit test: lời khai ở điểm xuất phát còn phần chưa duyệt (đã merge) → như trên. Test này đỏ khi máy bỏ kiểm "mọi phần đã được duyệt" ở đường đọc lời khai mới của REQ-1.
- Test hiện có `test_other_engine_version_is_refused` của `tests/engine/test_declaration.py` vẫn đạt mà không sửa.

## REQ-5 — Tài liệu mô tả cổng nói đúng hành vi mới
- Sources: src:1.3
- Durable: no

`docs/specs/SP3c-repo.md` §5.5 (quy tắc "máy đọc lời khai ở điểm xuất phát") và `docs/specs/SP4d4-release.md` §5 (engine tự kiểm sha256) nêu ngoại lệ: khi thay đổi của việc đã nằm trên nhánh đích và cổng chỉ đóng vì khác phiên bản hay sha256 của engine, `deploy` và `operate` vẫn chạy bằng lời khai đã duyệt ở điểm xuất phát, và không stage nào trước `deploy` chạy lại.

### Criteria
- Có unit test đọc hai file spec đó: mục §5.5 của SP3c và mục §5 của SP4d4 đều có một câu chứa cùng lúc cụm "đã nằm trên nhánh đích", chữ `deploy` và chữ `operate`.
- Test đó đỏ khi revert sửa đổi.

## REQ-6 — Hai tài liệu stale có sẵn nói đúng hiện trạng (FIND-14, docstring)
- Sources: src:1.3
- Durable: no

(a) Dòng "Dùng lại lượt trên điểm xuất phát khi trùng" ở `docs/specs/SP4b2-implement.md` §5.4 nêu đủ khóa hiện nay: commit xuất phát, digest lời khai đang đọc, digest bản lời khai ở đầu nhánh việc, phiên bản engine; và nói lượt chạy trong cây base dùng lệnh `test` của bản lời khai ở đầu nhánh việc (D-184). (b) Câu "Not run against a real Prometheus yet (D-179)." trong docstring của `tools/signals/prometheus.py` được thay bằng câu nói đúng: đã chạy trên Prometheus thật v3.17.0 ngày 2026-12-19 (D-185), trả `aw-signals/1`.

### Criteria
- Có unit test: docstring của `tools/signals/prometheus.py` không còn chứa "Not run against a real Prometheus" và chứa "D-185".
- Có unit test: mục §5.4 của spec SP4b2 có một câu chứa cùng lúc cụm "đầu nhánh việc" và chữ "khóa".
- Hai test đó đỏ khi revert sửa đổi.

## Out of scope

| Paragraph | Reason |
|---|---|
| src:1.1 | Tiêu đề của mục D-186; không mang yêu cầu. |
| src:1.2 | Cách làm việc trong phiên (ai gõ lệnh nào): các cổng "chỉ người" giữ nguyên theo hợp đồng hiện hành, không phải thay đổi. |
| src:1.5 | Việc kế sau việc engine (tài liệu `docs/guide/` "sau khi merge", adapter `Judge`/`Review`): mỗi cái một spec/plan riêng theo D-186. |
| src:1.6 | Ghi chú quan hệ của mục quyết định ("Thay thế: không"); không mang yêu cầu. |

## No abuse cases

none — việc chỉ cho `deploy` và `operate` chạy với lời khai đã duyệt ở điểm xuất phát khi thay đổi của việc đã nằm trên nhánh đích; hai lệnh còn chạy (`release`, `signals`) là lệnh đã khai và đã duyệt từ trước, chỉ đọc trạng thái của hệ thống ngoài; không mở API, quyền hay lệnh mới.

## Skipped stages

| Stage | Reason |
|---|---|

## Escaped defect
- Caused by earlier change: no
