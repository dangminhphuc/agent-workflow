# SP4d3 — Engine: `operate`

Trạng thái: **đã duyệt** (D-136; brainstorm: D-135). Quyết định nền: D-003, D-026, D-058, D-107, D-116, D-127. Luật: `interface/stages/07-operate.md` (`CAP-operate-01…03`), `interface/invariants.md`. Dữ liệu: `docs/specs/SP3a-data.md` (`operational-feedback.md`, `OPS-n`).

## 1. Mục tiêu và vì sao

Sau `deploy`, điều production cho thấy phải quay lại quy trình, không chỉ sống trong hệ thống giám sát. Hôm nay `aw next` ở một việc đã merge chỉ in “`operate` thuộc lát SP4d”. Lát này làm `operate` chạy được bằng máy.

**Xong lát này:** trên repo mẫu, từ một việc đã merge:
- `Release: no` → `aw next` báo `operate` xong ngay, không tạo mục (`CAP-operate-03`, nhánh “không phát hành”);
- bản phát hành đạt → người đặt `Window`; máy chạy lệnh `signals` của lời khai, lưu tín hiệu làm bằng chứng; agent không phải tác giả ghi mục `OPS-n` có con trỏ tới tín hiệu; người quyết từng mục (`new-work` hay `dismiss` kèm lý do, và hoàn tác nếu là sự cố đang chạy); `aw start` nhận một `OPS-n` làm nguồn; stage chỉ xong khi hết khoảng và mọi mục đã quyết.

**Giới hạn phải nói thẳng:** `Release: yes` và kết quả phát hành do hệ thống triển khai báo vẫn thuộc SP6 (`deploy.py` còn chặn `Release: yes`). Nên nhánh có tín hiệu **chưa chạy được trên luồng thật** cho tới SP6; trong lát này nó được kiểm bằng `delivery-result.md` dựng sẵn trong test và kịch bản e2e. Nhánh `Release: no` là nhánh duy nhất chạy trên luồng thật.

## 2. Mục tiêu / không mục tiêu / phản mục tiêu

Mục tiêu:
- `CAP-operate-01` (máy), `02` (agent), `03` (người) có nơi giữ như trong registry.
- Hợp đồng tín hiệu `aw-signals/1`: engine chỉ chạy lệnh đã khai và đọc JSON; không biết hệ thống giám sát nào (như `aw-deps/1`, SP4d1 §5.4).
- Mục thành việc mới đi qua `aw start` với nguồn `Kind: operate`, `Ref` trỏ `OPS-n` (SP3a §5.4).

Không mục tiêu:
- Chạy hoàn tác (đường lui trong `Runbook`), phát hành, nối hệ thống giám sát thật: SP6. Lát này chỉ **ghi** quyết định hoàn tác của người.
- Hook chặn lệnh của agent: SP5.
- Hậu kiểm sự cố, xếp ưu tiên việc mới (interface đã loại).
- Chạy nền: `aw` không có tiến trình nền.

Phản mục tiêu:
- Một mục mà nguồn là lời agent kể, không phải tín hiệu đã lưu.
- Stage xong khi còn mục chưa quyết, hay khi khoảng theo dõi chưa hết.
- Agent đã làm ra thay đổi ghi mục cho chính nó (`CAP-operate-02`).
- Tín hiệu có secret lọt vào bằng chứng hay terminal (`INV-015`).
- Lệnh `signals` sửa cây mã mà không bị phát hiện.

## 3. Ràng buộc
- Như SP4a §3: Python ≥ 3.9, chỉ thư viện chuẩn, `mypy --strict`, ba hệ điều hành; lệnh chạy bằng danh sách tham số (`runner.py`), không qua shell.
- JSON tín hiệu là dữ liệu không tin: chặn kích thước, loại ký tự điều khiển, chữ giống secret thì ẩn hay từ chối (như `deps._text`).
- Đồng hồ là tham số (test không ngủ thật).
- Lời khai cũ còn đọc được: kind `signals` là thêm, không đòi.

## 4. Phương án

| Chỗ | Chọn | Đã loại, và vì sao |
|---|---|---|
| Nguồn tín hiệu | repo khai một lệnh `signals`; engine đọc `aw-signals/1` (người chọn: đề xuất (c), D-135) | (a) chỉ nhánh không cần tín hiệu: bỏ ngỏ phần cốt lõi của stage; (b) người dán tín hiệu tay: không giữ được “máy ghi, không phải agent kể” (`CAP-operate-01`) |
| Hết khoảng theo dõi | theo thời gian: `Released at` + `Window`; hoặc ngay khi có hoàn tác | đếm số lần `aw observe`: không gắn với thời gian thật của bản phát hành |
| Chạy | `aw next` mỗi lần lấy tín hiệu mới và dừng với “còn theo dõi tới <giờ>” | tiến trình nền: không có chỗ chạy, trái “mỗi `aw next` tính lại từ file” |
| Bắt đầu việc từ mục | `aw start <tên> --ops <OPS-n>`, nguồn `Kind: operate` | người gõ lại nội dung mục thành nguồn: mất liên kết `OPS-n` |

## 5. Thiết kế

### 5.1 Lời khai
Bảng `Commands` thêm kind `signals`, dùng cho stage `operate`, `Report` đuôi `.json` bắt buộc (`formats/declaration.COMMAND_KINDS`, `REPORT_ENDINGS`, `REPORT_REQUIRED`). Mẫu lệnh (curl tới Prometheus, `gcloud`, script tự viết…) nằm trong tài liệu và gợi ý của `aw init`, không trong mã. Không khai `signals` mà bản phát hành đạt: `aw next` dừng, chỉ dẫn khai (người, không phải lỗi của agent).

### 5.2 Hợp đồng `aw-signals/1`
```
{"format": "aw-signals/1",
 "signals": [{"id": "s1", "kind": "metric|log|alert", "name": "...", "at": "2026-12-10T08:00:00Z",
              "text": "...", "value": 0.31}]}
```
`id` duy nhất trong báo cáo; `at` là giờ UTC có `Z`; `text` ngắn. Con trỏ tới tín hiệu: `sig:<lượt>.<id>` (mở rộng SP3a §5.2 và `pointers.py`; `OPS` rời khỏi `_LATER`). Mỗi lần chạy lưu một lượt `signals/<n>.json` trong bằng chứng của việc; lượt cũ không sửa.

### 5.3 Dữ liệu
`operational-feedback.md` theo SP3a: `Window`† (người đặt, dạng `<n>d` hay `<n>h`), `## OPS-n` với `Signal` (con trỏ `sig:`), mô tả, `Requirement`, `Rollback`†, `Decision`†. `Source` của mục lỗi gây hoàn tác là `delivery-result` (không phải `sig:`). `delivery-result.md` thêm `Released at` (giờ UTC, **chỉ máy ghi**, mặc định `none`; do SP6 điền khi phát hành thật). Đây là chỗ lát này đặt trước cho SP6 (§7, điều 1).

### 5.4 Thứ tự trong stage (như `loop.py`)
1. Không phát hành (`Release: no` ở `delivery.md`) → xong, không file nào.
2. Bản phát hành bị hoàn tác ở `deploy` → máy tạo `OPS-1` nguồn `delivery-result`, `Decision` buộc `new-work` (người chỉ xác nhận); không có khoảng theo dõi.
3. `Window` chưa đặt → chờ người (`aw set head Window 7d`).
4. Còn trong khoảng → máy chạy `signals`, lưu lượt mới, lọc secret.
5. Có lượt tín hiệu mà agent chưa đối chiếu → bước `agent` (người rà độc lập như `review`, không phải tác giả thay đổi): ghi mục cho mọi điều bất thường, mỗi mục có con trỏ `sig:` giải được (INV về con trỏ).
6. Mục chưa quyết → chờ người; mục là sự cố đang chạy thì người còn quyết hoàn tác (ghi `Rollback`†, chưa chạy: SP6). Quyết hoàn tác thì khoảng kết thúc ngay và mục thành `new-work`.
7. Xong khi: khoảng hết (hay hoàn tác) **và** mọi mục có `Decision`. Hết khoảng mà còn mục chưa quyết: không xong.

### 5.5 Lệnh
`aw next` và `aw status` mở rộng, không lệnh mới ngoài `aw start --ops`. `aw set head Window`, `aw set ops OPS-n Decision …` là lệnh chỉ-người sẵn có (mở rộng `taskcmd`/`commands` theo kiểu `aw set`).

### 5.6 Checker
`registry.py`: `operate` `01` (machine) có checker thật; `03` (human) có chỗ giữ; `02` (agent) qua `judge`. Bỏ “chưa làm, thuộc SP4d” cho `operate`.

## 6. Kiểm
Unit: đọc `aw-signals/1` (đúng, sai hình, secret, quá lớn); thứ tự §5.4; đồng hồ giả (hết khoảng, chưa hết); mục không có `sig:` hợp lệ bị bác; `aw start --ops`. E2E trên `.pyz`: `Release: no` xong ngay; một kịch bản dựng sẵn `delivery-result` có `Released at`, lệnh `signals` là script in JSON cố định, đi hết khoảng giả, một mục `new-work` → việc mới có nguồn `operate`.

## 7. Điều agent tự đặt (người sửa nếu không đồng ý)
1. Thêm `Released at` vào `delivery-result.md` (máy ghi, `none` khi chưa phát hành); SP6 sẽ điền.
2. Khoảng theo dõi tính theo giờ máy (đã đề xuất, người chấp nhận ở D-135).
3. Mỗi `aw next` trong khoảng chạy lại `signals` (một lệnh nhanh; lỗi lệnh thì dừng có nguyên nhân, không coi là “không có tín hiệu”).
4. Tên lệnh: `aw start --ops`, `Window` dạng `<n>d`/`<n>h`; plan có thể đổi nếu va chạm với lệnh sẵn có.
5. Lượt `signals` lưu ở bằng chứng của việc, không ở `aw-records`.

## 8. Còn mở
- Cách đo “agent không phải tác giả” khi cùng một mô hình: dùng cơ chế của `review` hiện có, không thêm cơ chế mới.
- Trần số mục và kích thước tín hiệu: đặt ở plan theo `limits` của lời khai.
