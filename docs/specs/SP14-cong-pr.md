# SP14 — Cổng merge trên pull request: `aw gate`

Trạng thái: **đã làm trên nhánh `feat/enhance-1-7`, chờ người xem** (D-229). Quyết định nền: D-131 (chữ ký để sau), D-211 (merge là việc của người), SP4c2 (`deploy`).
Mã: `src/aw/gate.py`, `tools/ci/aw-gate.yml`. Hướng dẫn: `docs/guide/cong-pr.md`.

## 1. Vì sao

Mọi luật của engine chỉ chạy trên máy của người. Trên GitHub, một nhánh `aw/…` chưa rà xong vẫn bấm merge được. Engine chỉ phát hiện sau đó (cảnh báo “merge ngoài cổng”).

**Mục tiêu:** một lệnh chỉ đọc cho CI, nói “merge được” hay “chưa, vì…”, để repo đích đặt làm mục bắt buộc.

**Không mục tiêu:** chạy lại test trên CI (CI của repo đã làm); chứng minh ai gõ dấu duyệt; tự merge.

**Phản mục tiêu:** cổng có bộ luật riêng rồi lệch dần khỏi `aw next`.

## 2. Phương án

| | Được | Mất |
|---|---|---|
| **A. Hỏi chính vòng lặp bằng `loop.peek` (chọn)** | không có luật thứ hai; luật mới của engine tự có ở cổng | lời báo là lời của `aw next`, viết cho người đang ở máy |
| B. Đọc `approvals.json` và tự đếm dấu | đơn giản, nhanh | phải chép lại luật từng stage, sẽ lệch |
| C. Chạy `aw next` trên CI | không thêm lệnh | `aw next` ghi, chạy test và gọi agent chấm; CI không có gì trong số đó |

## 3. `aw gate [--commit <sha>] [--json]`

Chạy ở nhánh `aw/<việc>`. Thứ tự:

1. `HEAD` đúng là `--commit`, nếu có. Pull request từ fork có thể mang tên một nhánh hợp lệ của repo.
2. Cây sạch: cổng chỉ xét thứ đã commit.
3. File của việc đúng như `state.json` ghi (`store.tampered`).
4. Không dấu duyệt nào đã commit bị mất, đọc từ đầu lịch sử nhánh (`kept_records.check`), không từ bộ đệm.
5. `loop.peek`: vòng lặp đang ở đâu nếu không ai làm gì.

Mở khi vòng lặp chỉ còn chờ `merge` ở `deploy`, hoặc đã qua merge (`operate`, `done`). Còn lại là đóng, kèm lời của vòng lặp. Mã thoát 0 hay 1. Không ghi gì.

JSON `aw-gate/1`: `work`, `commit`, `open`, `problems`, `stage`, `step`, `round` (lượt rà đã duyệt), `people` (tên → số dấu).

## 4. Workflow mẫu

- Đặt ở `tools/ci/aw-gate.yml`, **không** ở `.github/workflows/`: bật nó là việc của người (file hàng rào, và luật ở GitHub).
- Engine lấy từ nhánh đích; nhánh của pull request ở thư mục khác, đủ lịch sử. Không bước nào chạy mã của pull request.
- `pull_request`, không phải `pull_request_target`; `contents: read`; không dùng secret; tên nhánh không bao giờ vào dòng shell.
- Nhánh không phải `aw/…` và `aw/setup`: chỉ ghi một thông báo.

## 5. Giới hạn

- Dấu duyệt không có chữ ký, nên cổng không biết ai gõ (D-131). Cổng in tên và số dấu để người đọc.
- Pull request sửa được chính file workflow. Ruleset phải chặn việc đó; engine không chặn được.
- Checkout nông thì bước 4 thiếu lịch sử. Workflow mẫu đặt `fetch-depth: 0`, và một test giữ dòng đó.
