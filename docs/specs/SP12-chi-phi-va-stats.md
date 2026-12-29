# SP12 — Đo chi phí và `aw stats`

Trạng thái: **đã làm trên nhánh `feat/enhance-1-7`, chờ người xem** (D-227). Quyết định nền: D-047, D-048, D-226 (SP11), INV-015.
Mã: `src/aw/adapters/claude_agent.py`, `src/aw/judge.py`, `src/aw/stats.py`, `tools/log_report.py`.

## 1. Vì sao

Năm việc đã xong trong repo này cần từ 21 tới 38 dấu của người, 8 tới 30 lượt chấm, 1 tới 4 vòng rà. Không ai biết một việc tốn bao nhiêu tiền: Claude Code có nói ở
mỗi câu trả lời (`total_cost_usd`, `usage`), engine vứt đi. Muốn giảm chi phí (SP17, SP18) thì phải đo trước đã.

**Mục tiêu:** một lệnh nói một việc tốn bao nhiêu dấu của người, lượt chấm, vòng rà, thời gian chờ và tiền; so được các việc với nhau.

**Không mục tiêu:** đo phiên agent viết mã (engine không gọi phiên đó, nên không biết giá của nó); đặt trần chi phí; gửi số đi đâu.

**Phản mục tiêu:** số liệu thành bằng chứng cho một checker, hay thành lý do để agent rút ngắn việc.

## 2. Phương án

| | Được | Mất |
|---|---|---|
| **A. Lệnh chấm tự nói giá ở stderr, engine ghi vào log (chọn)** | engine không cần biết agent nào; lệnh chấm khác không nói thì vẫn chạy | giá chỉ có ở máy đã chạy |
| B. Ghi giá vào `judgements/*.json` | đi theo git | đổi khuôn bằng chứng, giá của máy này vào lịch sử git của repo đích |
| C. Đọc OpenTelemetry của Claude Code | có cả phiên viết mã | cần một nơi nhận số liệu, và buộc engine vào một agent |

## 3. Dòng `aw-usage:`

- Lệnh chấm hay rà **có thể** in ra stderr một dòng `aw-usage: {"asks": 2, "usd": 0.03, "input": 30, "output": 40, "cached": 600}`. Mọi trường đều không bắt buộc.
- `aw agent claude …` in dòng này ở cuối mọi lần chạy, kể cả lần hỏng: `asks` là số lần hỏi Claude Code (tối đa 2), các số kia cộng từ `total_cost_usd` và `usage`. `input` gồm cả token ghi vào đệm; `cached` là
  token đọc từ đệm. Lần nào Claude Code không nói giá thì không cộng gì.
- `usd` là **ước tính của Claude Code**, không phải hoá đơn (tài liệu của Claude Code nói vậy). Với gói thuê bao, nó là giá quy đổi.
- Engine chỉ nhận số không âm và hữu hạn, bỏ dòng này khỏi `said`, và ghi vào dòng `judge` của log các trường `asks`, `usd`, `tokens_in`, `tokens_out`, `tokens_cached`. Bản xuất rút gọn giữ cả năm trường.
- `tools/log_report.py` có thêm phần “Chi phí chấm, rà (ước tính)”, cộng theo lượt, kèm số lượt có báo giá.

## 4. `aw stats [<việc>] [--json]`

Chỉ đọc. Hai nguồn, in tách nhau:

- **Hồ sơ của việc** (đi theo git, máy nào cũng có): số dấu của người theo loại, số phát hiện người quyết `fix` hay `skip`, số lượt chấm theo người chạy (`command`, `manual`, `machine`), số lượt có phán không đạt, số
  vòng rà, và khoảng từ hồ sơ đầu tới hồ sơ cuối. Đọc ở nhánh `aw/<việc>`, rồi nhánh đó ở `origin`, rồi `HEAD`.
- **Log của máy này** (SP11): thời gian chờ người, chờ người gỡ kẹt, chờ phiên khác; giờ chấm, giờ chạy test và quét; chi phí. Không có log thì nói là không biết, không in số 0.

Ở worktree của một việc thì nói việc đó; ở checkout chính không nêu tên thì in bảng mọi việc kèm trung vị.

**Thời gian chờ** tính từ lúc `aw next` trả lời một bước của người tới lúc lần `aw next` kế tiếp **bắt đầu**. Chỗ chờ cuối cùng không tính khi chưa có gì theo sau. Vì vậy nó gồm cả giờ người đi ngủ.

**Tiền** in kèm “mới tính x/y lượt” khi có lượt không báo giá, để không ai đọc nhầm một tổng thiếu thành tổng đủ.

## 5. Giới hạn đã biết

- Việc làm ở nhiều máy: mỗi máy chỉ biết phần của mình. Log quá 8 MiB thì phần cũ mất (SP11 §3).
- Mỗi file hồ sơ là một lần gọi git: bảng năm việc mất chừng 1 giây ở repo này.
- Chưa có số thật của trường `usd`: chưa lượt chấm thật nào chạy với bản này (cần hạn mức Claude, xem `docs/viec-can-nguoi.md`).
