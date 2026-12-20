# Dùng với Claude Code

Bản này viết cho người dùng engine `aw` trong Claude Code. Adapter chỉ **chặn trước và chỉ đường**; kết quả vẫn do các
bước kiểm của engine quyết (D-004: không có Claude Code thì engine vẫn chạy).

## Vòng làm việc

1. Một lần cho mỗi repo: `aw init`, điền `aw/repo.md`, `aw approve declaration`, merge nhánh `aw/setup`. `aw init` ghi cả
   `.claude/commands/aw-start.md` (lệnh `/aw-start`) và `aw/aw.py` vào nhánh đó, để team review cùng lúc.
   - Đổi dòng `- Engine:` (ghim bản engine mới) thì phải `aw approve declaration` ở **nhánh đích** TRƯỚC khi
     `aw start` việc mới (D-172 phát hiện 3): cổng lời khai của việc đọc dấu ở điểm xuất phát của nó, dấu commit
     trên nhánh việc không đếm. Việc nào đã start trước khi duyệt thì duyệt ở đích, xoá worktree + nhánh việc rồi
     `aw start` lại (hay `aw sync` — nó đổi điểm xuất phát của việc).
   - Chi tiết cài đặt (lấy `aw.pyz` lần đầu, sha256) và bảng lỗi thường gặp: `docs/guide/cai-dat-va-loi.md`.
2. Ở checkout chính, mở Claude Code và gõ `/aw-start <YYYY-MM-DD-tên> --target <nhánh>`. Nó chạy `aw start` rồi dặn:
   “Mở phiên agent mới ở `<worktree>` rồi gõ `/aw-next`.” Hook chỉ nạp lúc một phiên bắt đầu, nên phải mở phiên mới.
3. Trong phiên ở worktree, gõ `/aw-next`. Agent lặp: `python3 aw/aw.py next` → làm → `python3 aw/aw.py save`. Tới bước
   chờ người, nó dừng và in các lệnh bạn phải gõ. Lệnh engine trong lệnh của agent luôn là
   `python3 aw/aw.py <lệnh>`: `aw` trần ở `PATH` có thể là bản engine khác (D-161 phát hiện 1).
4. `/aw-approvals` liệt kê các việc đang chờ bạn, kèm các lệnh và **các dòng sẽ được hỏi, theo thứ tự**. Bạn gõ các lệnh
   “chỉ người” (`aw approve …`, `aw answer …`) ở terminal của chính mình; agent không gõ thay.

`aw start` ghi vào worktree `.claude/settings.local.json`, `.claude/commands/aw-next.md`, `.claude/commands/aw-approvals.md`
(đã thêm vào exclude của git, nên không bị commit) và dấu vân của chúng ở `.aw/adapter/<tên>.json`. Nhánh đích chưa có
`aw/aw.py` thì không sinh `.claude/`; có rồi thì chạy `aw adapter claude`. File bị xoá hay sửa thì `aw next` cảnh báo
(không chặn); `aw adapter claude` ghi lại.

## Phát hành (`Release: yes`)

`aw` không phát hành và không hoàn tác; nó chỉ hỏi kết quả. Trước khi bắt đầu việc, `aw/repo.md` (đã duyệt, trên
nhánh đích) phải khai hai lệnh trong `## Commands`; thiếu một lệnh thì cổng trước merge không mở:

| Stage | Kind | Lệnh làm gì | `Report` |
|---|---|---|---|
| deploy | release | nhận thêm một đối số cuối là sha của commit merge, ghi `aw-release/1` | đuôi `.json`, tối đa một dòng |
| operate | signals | ghi `aw-signals/1` | đuôi `.json` |

```json
{"format": "aw-release/1", "status": "pending", "commit": "<sha đầy đủ>", "version": "v1.2.0",
 "at": "2026-12-16T08:00:00Z", "note": "..."}
```

- `status`: `pending`, `success`, `failed`, `rolled-back`. `pending` không cần trường nào khác; `success`, `failed`
  cần `commit`, `version`, `at`; `rolled-back` cần `at`, `note`.
- Bản được phát hành phải chứa commit đã merge (được thêm commit nâng phiên bản, hay gộp nhiều thay đổi).
- Lệnh không biết kết quả (mất mạng, chưa đăng nhập) thì thoát khác 0, đừng ghi `pending` hay `failed`.
- Trong vòng: ghi `Environment` và `## Rollback` → người `aw set head Release yes`, `aw confirm rollback`, merge →
  phát hành ở ngoài → `aw next` hỏi kết quả → `operate`. Người quyết hoàn tác (`aw set OPS-n Rollback yes`) thì
  việc chỉ xong khi lệnh `release` báo `rolled-back`.

## Hook chặn gì

`aw guard` chạy trước mọi lệnh gọi tool trong worktree của một việc.

| Tool | Luật |
|---|---|
| Đọc file, tìm file, tool không đụng gì | cho |
| Ghi file | `plan`…`breakdown`, `deploy`, `operate`: chỉ `.aw/draft/<tên>/`. `verify`: chỉ `review/<n>.md` trong đó. `implement`: nháp và mã. Không bao giờ: `.claude/`, `aw/`, `docs/aw/`, `.git/`, `.aw/` |
| Bash | một lệnh đơn (không `;` `&` `|` `>` `<` `$` backtick, ngoặc, xuống dòng ngoài nháy): `aw …`, `python3 aw/aw.py …`, hoặc `git status`/`diff`/`log`/`show`. Lệnh dự án đi qua `aw run -- <lệnh>` |
| WebFetch | chỉ URL nằm dưới `Ref` của một nguồn trong `## Sources`, hay `Where` của `## Extra sources` |
| WebSearch, MCP, tool mới | chặn, trừ khi `## Agent tools` mở |
| Subagent | cho; tool của subagent chịu cùng luật |

Khi máy đang chờ người, chỉ còn đọc và lệnh `aw`. Lời từ chối luôn là một câu chỉ cách làm đúng; agent làm theo.
`aw guard` gãy thì từ chối và nói rõ (không bao giờ cho qua).

## Mở thêm tool: `## Agent tools`

Mục không bắt buộc của `aw/repo.md`; đổi nó thì người duyệt lại như mọi phần khác.

```
## Agent tools

| Stage | Tool |
|---|---|
| design | WebSearch |
| all | mcp__context7__* |
```

`Stage` là một stage hay `all`; `Tool` là tên tool, được `*` ở cuối. Mục này chỉ mở `WebSearch` và các tool MCP/plugin;
không mở được ghi file, `shell` hay `fetch`.

## Giới hạn

- Hook chỉ nạp lúc phiên bắt đầu; dấu vân chỉ cho biết file còn nguyên, không chứng minh phiên đã nạp.
- Nếu lệnh hook không khởi động được (không có `python3`, thiếu `aw/aw.py`), Claude Code **chặn tool** (POC 5, D-157), nên không có chuyện tool chạy không có hook. `aw start` vẫn không sinh `.claude/` khi thiếu `aw/aw.py`, để người biết lý do ngay từ đầu.
