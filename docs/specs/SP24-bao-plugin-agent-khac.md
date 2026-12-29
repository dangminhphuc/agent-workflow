# SP24 — Báo ra ngoài, plugin, agent khác

Trạng thái: **đã làm trên nhánh `feat/enhance-1-7`, chờ người xem; plugin chưa phát hành** (D-238). Không đụng `interface/`.

## 1. Phạm vi

Ba thứ nhỏ, độc lập nhau: biết lúc việc chờ mình khi không ngồi ở máy; cài `aw` bằng một lệnh trong Claude Code; dùng `aw` với agent khác.

**Phản mục tiêu:** agent tự duyệt thay người; báo xong là duyệt được luôn mà không đọc gói.

## 2. Báo khi việc chờ người

Biến môi trường `AW_NOTIFY` là một lệnh của người (`src/aw/notify.py`). Hook `Stop` chạy nó khi lượt của agent **thật sự kết thúc** và có gói chờ người.

| Điểm | Chọn | Vì sao |
|---|---|---|
| Khai ở đâu | biến môi trường của người, không ở `aw/repo.md` | mỗi người một cách nhận; repo không được bắt máy người khác chạy lệnh |
| Chạy ở đâu | chỉ đường `aw person` của hook | lệnh agent gõ (`aw next`) không bao giờ chạy nó |
| Mấy lần | một lần mỗi gói, ghi ở `.aw/person/<việc>.told` | gõ `/aw` nhiều lần không bị báo lại |
| Nói gì | tên việc, cần gì, stage; **không có mã duyệt** | mã chỉ dành cho người đã đọc gói |
| Hỏng | nói một dòng, không in lệnh, không giữ lượt lại | lệnh có thể chứa khoá truy cập |

Đã loại: để Claude Code tự báo qua `terminalSequence` của hook. Tài liệu (`https://code.claude.com/docs/en/hooks`) chỉ nêu nó cho `Notification` và `StopFailure`, và nó không ra khỏi terminal.

## 3. Plugin

`python tools/plugin.py --pyz <aw.pyz của Release> --out dist/plugin` ghi một marketplace có một plugin `aw`: file engine và một lệnh `/aw:install`. Lệnh đó chạy `init` (repo mới) hay `adapter claude` (máy vừa clone), rồi bảo mở phiên mới.

Plugin **không chứa hook và không chứa `/aw`, `/aw-approve`**:

- Tài liệu nói hook của plugin chạy **thêm vào** hook của dự án, kể cả khi trùng lệnh. `aw start` đã ghi hook vào worktree, nên hai bản sẽ ghi lời của người hai lần.
- Lệnh của plugin luôn có tiền tố, thành `/aw:approve`. Hook và tài liệu đang nhận `/aw-approve`.

Plugin phải dùng đúng file của Release. `init` ghim sha256 của file đang chạy vào `aw/repo.md`, và wrapper chỉ tải bản có đúng sha256 đó.

**Chưa phát hành.** Cần người: chọn repo đặt marketplace, đẩy `dist/plugin` lên đó sau mỗi Release, rồi thử cài trong Claude Code thật.

## 4. Agent khác

`aw adapter text` in vòng làm việc bằng lời, `--judge` in lời dặn cho phiên chấm riêng (`src/aw/adapters/plain.py`). Lời lấy từ đúng chữ của `/aw-next` và `/aw-judge`; phần chỉ Claude Code có được thay, và chữ gốc đổi thì phép thay báo lỗi ngay khi nạp.

Không có hook nào đứng sau, nên trang `docs/guide/agent-khac.md` nói thẳng thứ bị mất và bảo người đặt giới hạn ở agent đó. Mọi checker, lượt chạy test và dấu duyệt gắn với nội dung giữ nguyên.

Đã loại: viết sẵn adapter cho từng agent. Mỗi agent một kiểu hook, và chưa ai cần cái nào cụ thể.

## 5. Kiểm

- `tests/engine/test_notify.py`: báo đúng một lần, không báo khi agent còn phải làm tiếp, lệnh hỏng hay chậm không giữ lượt và không lộ, lời cho agent khác không nhắc thứ nó không có, plugin đủ file và không có hook.
- `claude plugin validate --strict` (Claude Code 2.1.358): marketplace đạt; plugin đạt, với một nhắc nhở là chưa có biểu tượng.
- Lệnh `init` của `/aw:install` chạy thử trên một repo rỗng: tạo nhánh `aw/setup`, và `Engine` ghi đúng sha256 của file trong plugin.
- **Chưa thử:** cài plugin rồi gõ `/aw:install` trong một phiên Claude Code thật; `AW_NOTIFY` với một công cụ báo thật; một agent khác đi hết một việc.
