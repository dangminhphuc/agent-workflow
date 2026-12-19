# Requirements
- Proposed risk: normal
- Risk reason: đổi chữ thông báo của engine (sync, implement, keep, breakdown, repro) và một semantic đọc lời khai cho lượt tái hiện (theo phương án A của D-184), cùng chữ rule `CAP-plan-09` trong interface; không đụng `Sensitive code` (lời khai repo là `none`), không mở API, quyền hay lệnh mới nào để lạm dụng.
- Risk: none

## REQ-1 — Lượt chạy test tái hiện trong cây base đọc lời khai ở đầu nhánh việc (HEAD)
- Sources: src:1.1
- Durable: no

Theo phương án A của D-166/D-184: khi chạy test tái hiện trên mã tại điểm xuất phát (cây base), danh sách lệnh test dùng để soi được lấy từ lời khai ở đầu nhánh việc (HEAD), thay vì chỉ lời khai ở base; mục nhật ký đạt khi khớp một trong hai bản, không mở cửa cho lệnh chưa duyệt bao giờ.

### Criteria
- Có unit test: lời khai ở HEAD khai thêm lệnh test phủ file tái hiện mới (base không có) → lượt tái hiện trong cây base được tính đạt mà không cần khai cả hai lệnh; revert sửa đổi thì test đó đỏ.

## REQ-2 — Rule `CAP-plan-09` chỉ chấm bản chép hiện hành của mỗi nguồn
- Sources: src:2.1
- Durable: no

Chữ rule của `CAP-plan-09` trong `interface/stages/00-plan.md` sửa thành: bản chữ nguồn được chấm là bản **hiện hành** của nguồn đó — bản mới theo `Replaces` thay bản cũ; bản cũ chỉ còn là lịch sử. Chỉ đổi chữ rule; không đổi cơ chế chấm hay đóng băng (`CAP-plan-05` giữ nguyên).

### Criteria
- `interface/stages/00-plan.md` ghi rule mới có ý nghĩa trên; `python -m aw_compiler check --root interface` đạt và `interface/generated/overview.md` được sinh lại khớp.
- Gói chấm stage `plan` (do engine sinh từ hợp đồng) chứa chữ rule mới đó (unit test khẳng định chuỗi "hiện hành" có trong gói).

## REQ-3 — Lời nhắc `aw sync` nói rõ bước người từ chối work-item trước
- Sources: src:2.1
- Durable: no

Lời nhắc sau `aw sync` (lý do mở lại `plan` mà agent và người thấy) phải nêu đủ trình tự: người chạy `aw reject work-item` trước, rồi agent đặt `Base` của `work-item.md` sang đầu nhánh đích vừa kéo về và lưu lại để trình duyệt.

### Criteria
- Unit test: chữ lý do SYNC chứa mã lệnh `aw reject work-item` và nêu thứ tự (từ chối trước, sửa `Base` sau); revert thì đỏ.

## REQ-4 — Thông báo `Modified tests` gợi ý khai theo file
- Sources: src:3.1
- Durable: no

Khi máy từ chối vì test trỏ tới chưa được khai trong `Modified tests` (D-151 phát hiện 2), thông báo phải gợi ý có thể khai theo file (một dòng phủ cả file) thay vì đòi khai từng test cũ.

### Criteria
- Unit test: thông báo từ chối liên quan chứa gợi ý khai theo file (chuỗi gợi ý có mặt); revert thì đỏ.

## REQ-5 — Thông báo `Tests` in ví dụ con trỏ đúng lấy từ báo cáo cuối
- Sources: src:3.1
- Durable: no

Khi yêu cầu bị từ chối vì con trỏ `Tests` (D-151 phát hiện 3), thông báo phải in kèm một ví dụ con trỏ đúng dạng `test:<file>::<tên>` dựng từ tên test trong báo cáo JUnit cuối (dạng dotted đổi thành `<classname>::<name>`), không chỉ nêu dạng chung.

### Criteria
- Unit test: cho báo cáo JUnit có test dotted, thông báo chứa ví dụ `test:<file>::<classname>::<name>` đúng từ báo cáo đó; revert thì đỏ.

## REQ-6 — Thông báo khi danh sách được giữ rỗng nói rõ lý do
- Sources: src:3.1
- Durable: no

Sau `reject`, khi danh sách các dòng được giữ rỗng (D-151 phát hiện 5), khung báo cáo rà hay thông báo liên quan phải nói rõ "không có dòng nào được giữ vì Artifact đổi/toàn bộ bị từ chối" kiểu chữ trực tiếp, đừng để người đọc tự suy.

### Criteria
- Unit test: kịch bản kept rỗng cho ra thông báo nêu rõ danh sách rỗng và lý do; revert thì đỏ.

## REQ-7 — INV-013 từ chối sentinel `none` kèm chỉ dẫn khuôn đúng
- Sources: src:3.1
- Durable: no

Khi `## Skipped stages` ghi sentinel `none` thay vì bảng rỗng (D-151 phát hiện 7), lời từ chối của INV-013 phải chỉ rõ khuôn đúng: bảng rỗng (header còn, không dòng), không nhận `none`.

### Criteria
- Unit test: khai có `none` ở `## Skipped stages` → lời từ chối chứa chữ chỉ dẫn "bảng rỗng" và mã lỗi INV-013; revert thì đỏ.

## REQ-8 — Khi cascade vô hiệu hoá lượt đã làm, máy nêu rõ cái gì hết hiệu lực
- Sources: src:3.1
- Durable: no

Khi một artifact đầu vào đổi sau duyệt làm reopened/chấm lại hay mở lượt rà mới (D-151 phát hiện 8), đầu ra của `aw next` phải nêu tên artifact vừa đổi và những gì vừa hết hiệu lực (lượt rà mở lại, stage nào phải chấm lại).

### Criteria
- Unit test: đổi `change.md` sau khi có lượt rà → đầu ra bước kế nêu "change.md" và lượt rà mở lại; revert thì đỏ.

## REQ-9 — `aw repro` báo trước thời gian chạy full suite ở điểm xuất phát
- Sources: src:3.1
- Durable: no

Trước khi chạy full suite ở điểm xuất phát cho việc bugfix (D-151 phát hiện 9), đầu ra của `aw repro`/gói bước kế phải báo trước rằng lượt này chạy cả bộ test đã khai và có thể mất hàng chục phút.

### Criteria
- Unit test: chữ báo trước có mặt khi khai test tái hiện của việc bugfix; revert thì đỏ.

## Out of scope

| Paragraph | Reason |
|---|---|
| src:1.1 | Phần D-179 (Prometheus thật cục bộ bằng docker): xác minh vận hành của mẫu `tools/signals/prometheus.py`, không đổi mã engine — làm ngoài vòng này, kết quả ghi D riêng. |
| src:1.1 | Phần thẻ thử `v2.0.0.dev8` cho D-182 (tạo GitHub Release bằng tay trước bước publish): là bước deploy của chính việc này (`Release: yes`), không phải yêu cầu mã nguồn. |
| src:2.1 | Phát hiện 2 của D-183 ở phần cơ chế mới cho độ ổn định verdict: không làm; giải qua REQ-2 (chữ rule rõ hơn). |
| src:2.1 | Phát hiện 1 của D-183 ở phần đóng băng `CAP-plan-05`: giữ nguyên luật đóng băng, chỉ đổi chữ rule chấm ở REQ-2. |
| src:3.1 | Phát hiện 1, 4 và 6 của D-151: đã sửa từ trước (nhóm D-156/D-164/D-167/D-173), không nhắc lại trong việc này. |

## No abuse cases

none — việc chỉ đổi chữ thông báo, chữ rule interface và một semantic đọc lời khai đã duyệt; không mở API, quyền hay lệnh mới để lạm dụng.

## Skipped stages

| Stage | Reason |
|---|---|

## Escaped defect
- Caused by earlier change: no
