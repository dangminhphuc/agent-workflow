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

## POC 2 — hook `PreToolUse` sửa được tham số lệnh (D-122) — xong 2026-12-14

- Cách thử: hook `guard.py` (Python, đọc JSON ở stdin) trả `hookSpecificOutput` với `permissionDecision: "allow"`
  và `updatedInput` (thêm `--no-textconv --no-ext-diff` sau `git diff`); trả `permissionDecision: "deny"` kèm
  `permissionDecisionReason` cho `rm`. Phiên chạy ở `permission_mode: auto`.
- Kết quả:
  - **Sửa lệnh được.** Agent gọi `git diff a.txt`; `/proc/$$/cmdline` của shell cho thấy lệnh thật là
    `git diff --no-textconv --no-ext-diff a.txt`. Agent không được báo lệnh đã bị sửa (kết quả chỉ có output).
  - **Chặn được, lời từ chối tới agent nguyên văn**, dạng `PreToolUse:Bash hook error: <lý do>` (tiền tố do
    Claude Code thêm). `a.txt` còn nguyên. Agent coi đó là lỗi tool và không tự làm theo gợi ý `aw run`.
  - Đầu vào hook nhận: `session_id`, `transcript_path`, `cwd`, `permission_mode`, `hook_event_name`, `tool_name`,
    `tool_input` (cả lệnh `Agent` và `SubagentHandback` của subagent cũng qua hook — luật áp được cho subagent, D-123 điểm 6).
  - Tác dụng phụ: ở auto mode, khi hook sửa một lệnh trong một lượt có nhiều lệnh song song, bộ duyệt của auto
    mode từ chối xét các lệnh khác của lượt đó (“another call in this response was changed after auto mode
    reviewed it”) — agent phải gọi lại riêng. Không chặn, nhưng tốn lượt.
- Hệ quả cho spec: phương án C của D-122 làm được (buộc `--no-textconv --no-ext-diff` bằng `updatedInput`). Nên chỉ
  sửa lệnh khi cần, còn lại chặn kèm lời chỉ cách đúng; lời từ chối viết như chỉ dẫn (“Dùng `aw run …`”), vì agent
  đọc nó như một lỗi.

## POC 3 — subagent không tool (D-126) — xong 2026-12-14

- Cách thử: `.claude/agents/aw-notools.md` với `tools: ""`; `.claude/agents/aw-readonly.md` với `tools: Read`.
- Kết quả:
  - `tools: ""` → subagent chỉ có `SubagentHandback` (tool trả báo cáo), không đọc được file, không đoán nội dung.
    Danh sách agent của phiên chính vẫn ghi nó là “Tools: All tools” — hiển thị sai, quyền thật đúng.
  - `tools: Read` → chỉ có `Read` và `SubagentHandback`; không gọi được `Bash`.
  - Subagent chạy nền (async); báo cáo về phiên chính như một tin nhắn.
- Hệ quả cho spec: D-126 mục 3 (lượt `isolated` qua subagent không tool) làm được như đã chọn, không cần dự phòng.
  Thuộc SP5b, ghi ở đây để khỏi thử lại.

## POC 4 — sandbox `Bash` giới hạn mạng theo tên miền (D-123) — xong 2026-12-14

- Cách thử: `.claude/settings.local.json` có `sandbox.enabled: true`, `network.allowedDomains: ["example.com"]`;
  máy không có `bwrap`, `socat`.
- Kết quả: `curl https://example.com` → 200 và `curl https://pypi.org` → 200; không có thông báo nào;
  `HTTP_PROXY`/`HTTPS_PROXY` rỗng. **Sandbox tắt im lặng** khi thiếu gói hệ thống — cấu hình bật mà không chặn gì.
- Hệ quả cho spec: SP5a không dựa vào sandbox. Giữ giới hạn đã chấp nhận của D-123 điểm 3 (mạng bên trong
  `aw run` không chặn); nếu sau này dùng sandbox thì engine phải tự kiểm nó chạy thật (ví dụ proxy có mặt), vì
  Claude Code không báo khi nó tắt.

## POC 5 — hook không khởi động được thì Claude Code có chạy tool không (§5.1.2) — xong 2026-12-14

- Cách thử: Claude Code 2.1.346, chế độ không tương tác (`claude -p … --allowedTools Bash`), repo trống có `a.txt`, hook `PreToolUse` (`matcher: "*"`) gọi `python3 "$CLAUDE_PROJECT_DIR/.claude/hooks/missing.py"` (file không có). Yêu cầu: chạy `rm a.txt` và báo nguyên văn thông báo. Đối chứng: cùng yêu cầu, không có hook.
- Kết quả: **tool bị chặn.** `a.txt` còn nguyên; `permission_denials` có lệnh `Bash`; agent nhận thông báo `PreToolUse:Bash hook error: [python3 …missing.py]: python3: can't open file …: No such file or directory`. Đối chứng không hook: `a.txt` bị xoá.
- Hệ quả: giả định ở spec §5.1.2 (“Claude Code coi đó là lỗi không chặn và vẫn chạy tool”) sai ở bản này. Bỏ phần ghim trình thông dịch (D-157).
- Giới hạn: chỉ thử chế độ `-p`; chưa thử phiên tương tác. Task 9 để ý: nếu ở phiên tương tác hook gãy mà tool vẫn chạy thì xét lại D-157.
