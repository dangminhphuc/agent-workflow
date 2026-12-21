# Lệnh `signals`: cho `operate` đọc hệ thống giám sát

Sau khi một bản phát hành đạt, stage `operate` theo dõi nó trong một khoảng do người đặt (`aw set head Window 7d`).
Tín hiệu **do máy lấy**, không do agent kể (`CAP-operate-01`): engine chạy lệnh `signals` mà repo khai, đọc JSON
nó ghi ra, và giữ lại. Engine không biết hệ thống giám sát nào; lệnh là của repo. Hợp đồng `aw-signals/1` nằm ở
`docs/specs/SP4d3-operate.md` §5.2.

## Khai lệnh

Một dòng trong `## Commands` của `aw/repo.md` (người duyệt bằng `aw approve declaration` ở nhánh đích):

```
| operate | signals | `python3 tools/signals/health.py --url https://api.example.com/healthz --max-ms 800 .aw/signals.json` | `.aw/signals.json` |
| operate | signals | `python3 tools/signals/prometheus.py --url https://prom.example.com --lookback 24h --query up .aw/signals.json` | `.aw/signals.json` |
```

Chỉ khai **một** lệnh `signals`. `Report` đuôi `.json` là file lệnh ghi; đường dẫn đó cũng là đối số cuối của lệnh
(`<out.json>`). Engine không truyền thêm đối số nào cho lệnh này.

## Hai mẫu có sẵn (`tools/signals/`)

Chỉ dùng thư viện chuẩn của Python; chép cả thư mục `tools/signals/` vào repo của bạn (chạy được không cần gói `aw`) hay trỏ tới bản trong repo engine.

- `health.py <out.json> --url U [--max-ms N] [--timeout S=10] [--token-env NAME]`: một lần GET. Bình thường: một `metric`
  mỗi ngày. Không phải 2xx, chậm hơn `--max-ms`, quá hạn `--timeout` hay bị từ chối kết nối: một `alert` (dịch vụ không
  trả lời chính là điều cần báo). Lỗi khác khi hỏi (DNS không phân giải, không có đường mạng) có thể là mạng của máy chạy,
  không phải của dịch vụ: thoát mã 1, không báo cáo.
- `prometheus.py <out.json> --url U [--lookback 24h] [--query Q]... [--timeout S=10] [--token-env NAME]`: cảnh báo
  `ALERTS{alertstate="firing"}` trong khoảng lookback (kể cả cái đã tắt), và mỗi `--query` một `metric` mỗi chuỗi mỗi ngày.
  Lookback dài tự nới bước lấy mẫu (Prometheus từ chối truy vấn quá 11.000 điểm). Một cảnh báo bật lâu hơn lookback có
  `id` đổi mỗi ngày, nên mỗi ngày thành một lượt mới; đặt lookback dài hơn thời gian cảnh báo thường bật để bớt.

**`prometheus.py` đã chạy trên một Prometheus thật** (v3.17.0, ngày 2026-12-19): trả đúng khuôn, một `metric` `up=0` của
chính máy đó. Nó cũng đúng với API theo tài liệu và với server giả trong test (`tests/engine/test_signals_tools.py`,
e2e `test_e2e_deploy_9_…`). Mới chạy một lần trên một cấu hình; nếu thấy chỗ lệch ở máy của bạn, báo lại để sửa mẫu.

Token chỉ qua biến môi trường (`--token-env NAME` là **tên** biến), không bao giờ ở dòng lệnh hay trong báo cáo.

## Quy ước cho một lệnh `signals` tự viết

1. **Lỗi không phải "không có tín hiệu".** Mạng hỏng, HTTP lỗi, JSON sai: thoát mã khác 0 và không ghi báo cáo.
   Engine dừng và nêu nguyên nhân; nó không coi báo cáo thiếu là yên ổn.
2. **Báo cả cảnh báo đã kết thúc.** `aw next` chỉ chạy khi có người gọi, nên giữa hai lần có thể một cảnh báo bật rồi
   tắt. Dùng lookback bằng hay dài hơn khoảng cách giữa hai lần gọi.
3. **`id` ổn định, nội dung ổn định.** Engine chỉ giữ một lượt mới khi có tín hiệu mà **cả bản ghi** (`id`, `kind`,
   `name`, `at`, `text`, `value`) chưa thấy; mỗi lượt mới làm agent đọc lại. Vì vậy: `id` là băm của tên và giờ bắt đầu;
   `at` của chỉ số cắt về 00:00 UTC; `value` làm tròn; không đưa độ trễ đo được hay giờ chạy vào `text`.
4. **Không in secret.** `text` ngắn, một dòng, in được; engine từ chối cả báo cáo nếu một trường giống secret, nên làm
   sạch trước (mẫu có `common.clean`).
5. **Chạy định kỳ ngoài engine.** Không có daemon. Gọi `python3 aw/aw.py next` ở worktree của việc theo chu kỳ (cron, hay
   `/loop` của Claude Code); khoảng theo dõi chỉ có tín hiệu khi có lần gọi.

## Khi không với tới hệ thống giám sát

Lệnh thoát mã khác 0 (quy ước 1), `aw next` dừng với lời nêu nguyên nhân, và `operate` không xong. Sửa kết nối hay
đổi sang lệnh khác (một repo không có Prometheus dùng `health.py`, hay viết lệnh cho log, Cloud Monitoring…) rồi gọi
`aw next` lại. Đổi lệnh là đổi lời khai: người duyệt lại ở nhánh đích.
