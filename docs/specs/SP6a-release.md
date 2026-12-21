# SP6a — Phát hành: kết quả từ hệ thống triển khai, hoàn tác

Trạng thái: **đã duyệt** (D-177; brainstorm: D-176). Luật: `interface/stages/06-deploy.md` (`CAP-deploy-03`, `04`), `07-operate.md` (`CAP-operate-01`). Nền: D-003, D-025, D-026, D-135, D-175; SP4c2, SP4d3.

## 1. Mục tiêu và vì sao

`Release: yes` đang bị chặn trước merge, nên `operate` chưa từng chạy trên luồng thật. Xong SP6a: một thay đổi thật của repo engine đi từ merge → tag `v*` → GitHub Release → `deploy` xong → `operate` xong.

## 2. Phạm vi

Mục tiêu:
- Mở `Release: yes`; kết quả phát hành do máy lấy qua lệnh `release` repo khai.
- Phát hành hỏng và hoàn tác được ghi và chặn đúng như `CAP-deploy-04`, `CAP-operate-01`.
- Repo engine có script `release` và `signals` thật.

Không mục tiêu: engine hay agent bấm phát hành hoặc chạy hoàn tác (kể cả theo runbook); giám sát thật cho dịch vụ (SP6b); tự kéo góp ý PR, ticket (D-127); tín hiệu bảo mật mặc định; template `Operate`; đổi semantic đọc lời khai (D-166).

Phản mục tiêu: kết quả phát hành do người hay agent gõ; `deploy` xong khi chưa có báo cáo đạt hay đã hoàn tác; một lần lấy báo cáo lỗi bị hiểu là "đạt" hay "chưa hoàn tác" rồi đóng stage; engine biết tên CI hay GitHub.

## 3. Phương án

| Cách đưa kết quả vào | Được | Mất |
|---|---|---|
| **(a) Repo khai lệnh `release`, engine chạy để hỏi** (chọn) | engine không biết CI nào; CI không cần quyền ghi; giống `aw-signals/1` | chỉ cập nhật khi có người gọi `aw next` |
| (b) CI ghi lên `aw-records` | có ngay khi phát hành xong | CI cần quyền ghi và chạy engine |
| (c) Người gõ tay | không cần lệnh | trái `CAP-deploy-04` (máy ghi) |

| Bản phát hành so với bản merge | Được | Mất |
|---|---|---|
| (A) trùng | chặt nhất | commit nâng phiên bản hay việc khác merge chen vào làm việc trước không bao giờ xong |
| **(B) chứa commit đã merge** (chọn) | cho nâng phiên bản và gộp nhiều thay đổi | commit sau gỡ mất thay đổi thì máy không phát hiện |

## 4. Thiết kế

### 4.1 Sửa interface (người duyệt cùng spec này)
`CAP-deploy-04`, câu "Phiên bản được phát hành trùng phiên bản đã merge." thành: **"Bản được phát hành chứa commit đã merge; máy ghi phiên bản và commit được phát hành."**

### 4.2 Lời khai
Kind `release` (stage `deploy`, đã có) thành bắt buộc có `Report` đuôi `.json`. Engine luôn thêm một đối số cuối: sha đầy đủ của commit merge. Lệnh chỉ đọc; sửa cây mã thì bị từ chối (như mọi lệnh đã khai). Tối đa một dòng `release`.

### 4.3 Hợp đồng `aw-release/1`
```
{"format": "aw-release/1", "status": "pending|success|failed|rolled-back",
 "commit": "<sha đầy đủ của bản phát hành>", "version": "v2.0.0.dev6",
 "at": "2026-12-16T08:00:00Z", "note": "..."}
```
- `pending`: chỉ cần `status`.
- `success`, `failed`: thêm `commit`, `version`, `at`.
- `rolled-back`: thêm `at`, `note` (vì sao).
- Dữ liệu không tin: giới hạn kích thước, ký tự in được, từ chối chữ giống secret (như `signals.py`).
- `commit` phải có trong repo sau khi fetch và phải chứa commit merge; nếu không, dừng và nêu lý do, không ghi.

Mỗi báo cáo khác lượt trước được lưu vào bằng chứng của việc (`release.json`, chỉ thêm).

### 4.4 Trước merge
`Release: yes` chỉ qua cổng khi:
- `delivery.md` có `Environment` và `## Rollback` viết thật, người đã `aw confirm rollback` (xác nhận gồm cả `Environment`);
- lời khai **ở điểm xuất phát của việc** có lệnh `release` và lệnh `signals`. Kiểm trước merge để không kẹt sau merge.

`aw set head Release yes` không còn dẫn tới lời từ chối "thuộc SP6". `Release: no` giữ nguyên.

### 4.5 Sau merge, trong `deploy`
Sau khi ghi `delivery-result.md` như hiện nay, `aw next` chạy `release`:

| Báo cáo | `delivery-result.md` | Bước |
|---|---|---|
| `pending` | không đổi | dừng chờ: phát hành chưa xong |
| `success` | `Released version`, `Released commit` (trường mới), `Released at` | `deploy` xong |
| `failed` | không đổi | dừng: người hoàn tác hoặc phát hành lại, ở ngoài |
| `rolled-back` | `Rolled back: <note>`, kèm `Released *` nếu báo cáo có | `deploy` xong; `operate` tạo mục lỗi (đã có) |
| lệnh lỗi, báo cáo sai | không đổi | dừng, nêu nguyên nhân |

Người không phải ghi quyết định riêng khi `failed`: việc họ làm ở ngoài thể hiện qua báo cáo kế. `aw status` không chạy lệnh.

### 4.6 Trong `operate`
- Khi còn theo dõi, mỗi `aw next` chạy `release` trước `signals`. `rolled-back` → ghi `Rolled back`, khoảng theo dõi kết thúc, phải có mục `Source: delivery-result`.
- Báo cáo khác sau khi đã `success` (`pending`, `failed`, lỗi) không xoá kết quả đã ghi; `failed` và lỗi thì dừng nêu nguyên nhân.
- Người quyết `Rollback: yes` ở một mục: `operate` **chưa xong** cho tới khi `release` báo `rolled-back`. Máy ghi giờ hoàn tác vào trường mới `Rolled back at` của mục đó (chỉ máy ghi; không tính vào digest, nên quyết định của người không mất hiệu lực).

### 4.7 Repo engine
- `tools/release_status.py <sha>`: tìm tag `v*` cũ nhất chứa sha; hỏi `gh release view` và lượt chạy `release.yml`; in `aw-release/1`. Không có tag hay còn chạy → `pending`; workflow hỏng → `failed`; có Release → `success`; Release bị đánh dấu pre-release → `rolled-back`.
- `tools/release_signals.py`: tối thiểu, đủ để đi trọn vòng: các lượt chạy GitHub Actions (`ci.yml`, `release.yml`) kết thúc sau khi lần chạy `release.yml` đạt gần nhất kết thúc — kể cả chính lần chạy phát hành (tín hiệu đầu tiên của bản phát hành: không có tín hiệu nào thì `operate` không xong) và lượt tạo trước đó, như lần CI của cùng lần đẩy với thẻ — cùng issue mở tạo từ lúc lần chạy đó bắt đầu, in `aw-signals/1`. Giờ của tín hiệu một lượt chạy là giờ nó kết thúc. Tín hiệu của một CLI mỏng, chấp nhận.
- `aw/repo.md` thêm hai dòng lệnh; người duyệt lại lời khai.
- Gợi ý của `aw init` và `docs/guide/` nêu hai lệnh.

## 5. Kiểm
- Unit: đọc `aw-release/1` (đúng, sai hình, secret, quá lớn); từng dòng bảng §4.5; commit không chứa merge; cổng trước merge; §4.6; `aw status` không chạy lệnh; hai script (giả `git`/`gh`).
- E2E trên `.pyz`: repo mẫu với script `release` giả đi `pending` → `success` → `operate` → `done`; một kịch bản `rolled-back`.
- Thử thật: một việc trên repo engine. Đẩy tag tạo **GitHub Release thật**; người làm bước đó.

## 6. Agent tự đặt (người sửa nếu không đồng ý)
1. Quy ước hoàn tác của repo engine là đánh dấu Release thành pre-release.
2. Phát hành đầu tiên chứa commit là bản được xét; bản sau không thay nó.
3. Đòi cả lệnh `signals` trước merge khi `Release: yes`.
4. Đã merge với `Release: yes` rồi đổi ý không phát hành: không có đường riêng ở SP6a; việc dừng ở `deploy` cho tới khi phát hành.
5. Tên trường `Released commit`, `Rolled back at`.
