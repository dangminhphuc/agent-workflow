# Thiết kế hiện tại: người và agent trong SP5a (tài liệu để nghiên cứu)

Ngày: 2026-12-15. Mục đích: mô tả đúng thiết kế đang chốt để tìm giải pháp tốt hơn. Không phải quyết định mới. Nguồn: `docs/decisions.md` (D-122…D-127, D-149, D-151, D-153, D-161, D-168, D-170) và `docs/plans/SP5a-*.md`.

## 1. Bài toán

Engine `aw` chạy quy trình SDLC có bước người phải duyệt (dấu duyệt theo digest, câu hỏi `Q-…`, ngoại lệ `EXC-…`, trường `†` chỉ người viết). Agent (Claude Code hiện tại, Cursor chưa có) làm phần lớn việc. Câu hỏi thiết kế: người làm "chỉ người" ở đâu và làm sao biết agent không tự làm thay.

## 2. Các bên

| Bên | Vai trò | Giới hạn |
|---|---|---|
| Người | Duyệt, trả lời, xác nhận, viết trường `†` | Phải dùng terminal tương tác thật để gõ `yes` (D-124) |
| Agent (Claude Code) | Làm bước `work`/`fix`, gọi `aw next`, `aw save`, dừng ở bước `human` | Bị hook chặn lệnh ngoài luật (D-122, D-123); không được gõ lệnh "chỉ người" |
| Engine `aw` | Máy trạng thái không nhớ "stage hiện tại"; mỗi `aw next` tính lại từ file, dấu duyệt, `state.json` | Không biết agent là ai |
| Repo đích | Chứa `aw/aw.py` (wrapper ghim engine), `aw/repo.md` (lời khai), `.claude/` (adapter) | — |

## 3. Các lớp kỹ thuật

1. **Wrapper `aw/aw.py`** (`aw init`, D-161): người và agent đều gọi `python3 aw/aw.py <lệnh>`, không gọi `aw` trần (máy người có thể có wrapper v1).
2. **Terminal duyệt** (`console.TtyConsole.interactive()`, `approvals.py`): lệnh "chỉ người" yêu cầu TTY và `yes`. Đây là cơ chế đảm bảo chính.
3. **Adapter Claude Code** (`.claude/`, sinh bởi `aw start` trong worktree, D-125):
   - `/aw-start <tên> <nhánh>`: chạy `aw start`, rồi bảo người mở phiên mới ở worktree (D-126 mục 1, thay thế D-125 mục 1).
   - `/aw-next`: vòng lặp của agent; dừng ở `human`/`stuck`/`session`/`done`.
   - `/aw-approvals`: chỉ đọc; gom `aw status`, `aw show`, in câu lệnh và trình tự nhập.
   - Hook `PreToolUse`: chặn `Bash` ngoài dạng lệnh đơn (luật C, D-122); chặn ghi `.claude/`, `aw/`, file dấu duyệt (D-123).
   - `aw next` kiểm dấu vân adapter; lệch thì báo và ghi lượt chạy không có hook (D-123 mục 4).
4. **Subagent** (`aw-judge`, `aw-reviewer`): chỉ cho bước `session`, lát SP5b, sau 5a (D-126).

## 4. Luồng chuẩn

```
Người (terminal)      python3 aw/aw.py init / source add / approve declaration
Người (terminal)      python3 aw/aw.py start <tên> --target <nhánh>
Người (Claude Code)   mở phiên mới ở worktree
Người (Claude Code)   /aw-next
Agent                 work/fix → aw save → aw next … (lặp)
Agent                 gặp human: dừng, in lệnh cần gõ
Người (Claude Code)   /aw-approvals (đọc)  →  Người (terminal) gõ lệnh, trả lời từng dòng, yes
Người (Claude Code)   /aw-next tiếp
```

Ma trận đầy đủ theo bước, bên, nơi gõ: xem bảng trong phiên trước (đã đưa cho người).

## 5. Quyết định chính và lý do

| Quyết định | Nội dung | Lý do | Trạng thái |
|---|---|---|---|
| D-122 | Hook chặn Bash ở mức C: một lệnh đơn, không toán tử shell | Chặn lách qua `;`, `&&`, `|`, redirect | Đang dùng |
| D-123 | Quyền ghi theo stage, chặn `.claude/`, `aw/`, dấu duyệt | Agent không sửa luật | Đang dùng |
| D-124 | Duyệt ở terminal thật, không duyệt trong chat (A) | Chỉ người đồng ý được; B yếu hơn; C khác theo OS | Đang dùng; POC `! aw approve` chưa có kết quả ghi lại |
| D-125 | Chỉ hai lệnh agent: `/aw-start`, `/aw-next` | Ít bề mặt | Đang dùng |
| D-126 | `session` giao subagent, không bảo người mở phiên mới | Ngữ cảnh sạch | Đề xuất, SP5b |
| D-127 | Cắt SP5a/5b; POC trước spec | Giảm rủi ro | Đang làm |
| D-149 | Cho agent gõ `yes` thay người ở `aw-trail` | Thử nghiệm | Chỉ repo thử |
| D-153 | Tiêu chí đóng SP5a: người gõ mọi lệnh "chỉ người" ở repo thật | Kiểm chứng ràng buộc | Chưa đạt |
| D-161 | Ủy quyền trọn vòng ở `aw-trail2`; không đóng SP5a | — | Chỉ repo thử |
| D-170 | Chuẩn bị lần thử người-gõ-thật (`2026-12-15-thong-bao-kept-rong`) | — | Chờ người |

## 6. Điểm đã biết là yếu

1. **Ma sát chuyển phiên:** người đổi giữa phiên Claude Code và terminal ở mỗi bước `human`.
2. **Ràng buộc là quy ước ở lớp agent:** hook chặn được lệnh của agent, nhưng không ngăn người ủy quyền gõ `yes` thay (đã xảy ra ở D-149, D-161).
3. **POC chưa xong:** `! aw approve …` trong ô chat có phải terminal thật không (D-127 mục 3). Nếu không, đường "người gõ trong chat" bị chặn, và ma sát có thể còn lớn hơn.
4. **Chỉ một adapter:** Claude Code. Cursor chưa có (D-127: "để sau"), nên ràng buộc không đồng nhất giữa các agent.
5. **Hook phụ thuộc phiên:** hook chỉ nạp lúc bắt đầu phiên (POC 2) nên phải mở phiên mới sau `/aw-start`.
6. **Lỗi PATH/wrapper:** `aw` trần có thể trỏ nhầm bản v1 (D-161, phát hiện 1 của `aw-trail2`).
7. **Chưa có số đo:** số lệnh người gõ và thời gian chuyển phiên trong một lần thử thật (sẽ có ở D-170).

## 7. Câu hỏi để nghiên cứu

1. Có mẫu nào tách "người duyệt" và "người nhập liệu" mà agent vẫn điều khiển được luồng? Các hệ thống approval của CI/CD (GitHub environments, GitLab protected manual jobs, Terraform Cloud apply approval) giải quyết thế nào?
2. Có cách xác nhận người thật ngoài TTY (ví dụ khóa phần cứng, passkey, xác nhận qua thiết bị khác) đủ rẻ cho công cụ CLI nội bộ không?
3. Claude Code có cơ chế nào để người xác nhận trong phiên (hỏi quyền, `!`) mà agent không gửi được không, và nó có đủ bảo đảm như TTY không?
4. Có nên thu hẹp ma sát bằng cách gom các lệnh "chỉ người" lại thành một điểm duyệt (batch approval) để giảm số lần chuyển phiên không?
5. Cách đo: số lệnh người gõ, số lần chuyển phiên, số lần agent cố lách, trên một lần thử repo thật.

## 8. Phạm vi và ràng buộc khi thay đổi

- Thay đổi quyết định đã chốt: thêm `D-NNN` mới ghi `Thay thế: D-…`, không sửa entry cũ (CLAUDE.md).
- Code và identifier bằng tiếng Anh; tài liệu bằng tiếng Việt.
- Giữ build `.pyz` tái lập được và portable Windows (CLAUDE.md).
