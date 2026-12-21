# SP6b — Giám sát thật: mẫu lệnh `signals`, tài liệu, dọn `operate`

Trạng thái: **đã duyệt** (D-179; brainstorm: người chọn phương án (b) và gộp việc nhỏ). Luật: `interface/stages/07-operate.md` (`CAP-operate-01`, `03`). Nền: D-135 (`aw-signals/1`), D-176, D-178; SP4d3, SP6a.

## 1. Mục tiêu và vì sao

Sau SP6a, `operate` chạy được trọn vòng, nhưng tín hiệu duy nhất là `tools/release_signals.py`: lượt chạy GitHub Actions và issue mở của một CLI. Xong SP6b: một repo có dịch vụ chạy liên tục khai được lệnh `signals` đọc hệ thống giám sát thật mà không viết script từ đầu, và có bằng chứng (test e2e) rằng một cảnh báo thật đi tới mục `OPS-n`.

## 2. Phạm vi

Mục tiêu:
- Hai mẫu lệnh `signals` dùng được ngay: Prometheus HTTP API và health check HTTP.
- Quy ước viết lệnh `signals` (mục 4.2), ghi ở `docs/guide/signals.md`.
- Test e2e trên `.pyz` với server HTTP giả chạy cục bộ.
- Dọn ba điều nhỏ của `operate` (mục 4.4) và template riêng cho `Operate`.

Không mục tiêu: thử trên dịch vụ thật đang chạy (để lần sau khi có dịch vụ); daemon, push hay webhook (giữ mô hình kéo của D-135); đổi hợp đồng `aw-signals/1`; engine biết tên hệ thống giám sát nào; tự kéo góp ý PR, ticket (D-127), tín hiệu bảo mật mặc định.

Phản mục tiêu: mẫu lệnh làm mất cảnh báo đã bật rồi tắt giữa hai lần `aw next`; lỗi mạng hay lỗi API bị đọc là "không có tín hiệu"; token hay URL có khoá lọt vào tín hiệu hay bằng chứng.

## 3. Phương án

| Đích thử | Được | Mất |
|---|---|---|
| (a) dựng dịch vụ nhỏ thật | sát thực tế nhất | tốn công dựng và duy trì; engine không cần |
| **(b) mẫu lệnh + server giả** (chọn) | ra thứ dùng được ngay; kiểm được hợp đồng | chưa chứng minh trên hệ thống thật |
| (c) đóng SP6 sau 6a | không tốn công | `CAP-operate-01` chỉ có tín hiệu của một CLI |

## 4. Thiết kế

### 4.1 Mẫu lệnh (`tools/signals/`, chỉ stdlib, `urllib`)
- `prometheus.py <out.json> --url U [--lookback 24h] [--query Q]…`: lấy cảnh báo qua `query_range` của `ALERTS{alertstate="firing"}` trong khoảng lookback (có cả cảnh báo đã tắt), cộng tuỳ chọn các truy vấn chỉ số (`--query`, mỗi cái một tín hiệu `metric` với giá trị cuối).
- `health.py <out.json> --url U [--max-ms N]`: một lần GET; trạng thái khác 2xx, quá hạn hay chậm hơn `--max-ms` là tín hiệu `alert`; bình thường là một tín hiệu `metric` (độ trễ).
- Token qua biến môi trường tên do tham số chỉ (`--token-env NAME`), không qua dòng lệnh.

### 4.2 Quy ước cho lệnh `signals` (vào `docs/guide/signals.md`)
1. Ghi `aw-signals/1` ra file `Report`; lỗi mạng, HTTP lỗi hay JSON sai: thoát mã khác 0, không ghi báo cáo (không phải "không có tín hiệu").
2. Trả cả cảnh báo đã kết thúc trong khoảng lookback, vì `aw next` chỉ chạy khi có người gọi. Lookback phải bằng hay dài hơn khoảng cách giữa hai lần gọi.
3. `id` ổn định giữa các lần chạy (băm của tên cảnh báo và giờ bắt đầu), để lookback chồng nhau không tạo tín hiệu trùng; engine chỉ lưu lượt khi có tín hiệu mới.
4. Không in secret; `text` ngắn, in được.
5. Chạy định kỳ bằng cron hay `/loop` gọi `aw next`; engine không có daemon.

### 4.3 Kiểm
- Unit: từng mẫu với server giả (`http.server` trong test): cảnh báo đang bật, đã tắt, không có, lỗi HTTP, JSON sai, id ổn định qua hai lần chạy, secret trong nhãn.
- E2E trên `.pyz`: repo mẫu khai `signals` là `prometheus.py` trỏ server giả; `delivery-result` dựng sẵn có `Released at`; lần 1 không tín hiệu, lần 2 server giả bật cảnh báo → có lượt tín hiệu → mục `OPS-n` → quyết `new-work`.

### 4.4 Việc nhỏ gộp vào
1. Template riêng cho `Operate` (hiện dùng chung).
2. `at` của `failed`/`rolled-back` là giờ chạy script nên mỗi `aw next` thêm một mục bằng chứng `release.json`: chỉ thêm khi nội dung khác, không tính `at` do script tự đặt khi báo cáo không có `at`.
3. `CAP-operate-01` nói "ở deploy" mơ hồ: sửa chữ cho khớp (sửa interface, người duyệt cùng spec này).
4. Câu bước `operate` bị lặp: gọn lại.

Các Minor khác của D-178 (note `none`, `Environment` trống, luật "tối đa một `release`", chú thích cũ) không chạm `operate`, giữ ở backlog.

## 5. Agent tự đặt (người sửa nếu không đồng ý)
1. Chỉ stdlib cho mẫu lệnh, để chạy được không cần cài gì và hợp quy tắc di động (Windows, Python 3.10+).
2. Mẫu lệnh nằm ở `tools/signals/`, không đóng vào `.pyz` (engine không biết hệ thống nào).
3. Lookback mặc định 24h.
4. `docs/guide/signals.md` ghi rõ trạng thái của mẫu `prometheus.py`: khi viết spec là chưa thử trên Prometheus thật (người đã biết, D-179); từ lần chạy thật ngày 2026-12-19 trang ghi là đã chạy (sửa theo D-194).
5. Việc 4.4.2: plan đọc mã `operate` rồi chốt cách làm; nếu hoá ra đổi định dạng bằng chứng thì quay lại hỏi người.

## 6. Còn mở
- Engine có truyền gì cho lệnh `signals` ngoài đường dẫn `Report` (ví dụ giờ phát hành)? Plan kiểm trong `operate.py`; nếu không, lookback cố định như 4.2 đủ dùng.
