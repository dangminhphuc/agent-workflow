# SP5a — kết quả POC (D-127 mục 3)

Ghi chép tạm, gộp vào spec SP5a khi viết. Mã thử ở ngoài repo: `/home/dangminhphuc/github/aw-poc-sp5a`
(hướng dẫn chạy ở `POC.md` của nó). Claude Code 2.1.346, Linux (WSL2).

## POC 1 — `! aw approve …` có là terminal thật (D-124) — xong 2026-12-14

- Cách thử: người gõ trong ô chat của Claude Code
  `! python3 -c "import sys; print(sys.stdin.isatty(), sys.stdout.isatty())"` — đúng phép thử của
  `console.TtyConsole.interactive()`.
- Kết quả: `False False`. Lệnh `!` **không** là terminal thật; `aw approve` gõ theo cách này bị từ chối.
- Hệ quả: giữ phương án A của D-124 — `/aw-approvals` chỉ in lệnh, người gõ ở terminal của mình.
  Không đổi quyết định nào.

## POC 2 — hook `PreToolUse` sửa được tham số lệnh (D-122) — chưa chạy

## POC 3 — subagent không tool (D-126) — chưa chạy

## POC 4 — sandbox `Bash` giới hạn mạng theo tên miền (D-123) — chưa chạy

- Ghi nhận trước khi chạy: máy thử không có `bwrap` và `socat` (sandbox của Claude Code trên Linux/WSL2
  cần cả hai) — sandbox không có sẵn nếu không cài thêm gói hệ thống.
