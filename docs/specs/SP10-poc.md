# SP10 — kết quả thử hook (spec §9)

Mã thử ở ngoài repo: `~/github/aw_poc_sp10` (cách chạy: `HUONG-DAN.md` của nó). Claude Code 2.1.358, Linux (WSL2).

## Phần tự động, `claude -p` — xong 2026-12-24

| Thử | Kết quả |
|---|---|
| `/aw-approve ZZZZ` (mã sai) | hook chặn; lý do và cả gói hiện ra nguyên văn; agent không được gọi |
| `/aw khoá sau 3 lần, "không phải 5"` | hook nhận đúng từng chữ, kể cả dấu và nháy kép; chữ của engine hiện ra; agent được gọi tiếp |
| `/aw-approve EA79` (mã đúng) | dấu được ghi trong hook; chữ “ĐÃ GHI DUYỆT” hiện ra; agent chạy tiếp luôn, người không phải gõ thêm |
| Hook `Stop` trả `systemMessage` | có hiện, agent không chạy tiếp (tài liệu không nói rõ điều này) |

**Phát hiện:** Claude Code thêm tiền tố vào chữ của hook: `UserPromptExpansion says:` một lần, còn `Stop says:` ở **từng dòng** của chữ nhiều dòng. Chữ
trong `reason` khi chặn thì không bị thêm theo từng dòng. Nếu phiên tương tác cũng vậy thì gói in bằng `Stop` khó đọc, và §5.3 của spec phải chọn cách hiện khác.

**Phần P5 đã biết** (đọc luật của `aw guard`, `dev11`): `claude -p` và tool `Skill` bị chặn; `aw person` lọt, SP10a phải chặn.

## Phiên tương tác, người gõ — chờ

| # | Kết quả |
|---|---|
| P1 lệnh người gõ tới hook, chữ hiện ra, agent chạy tiếp | chờ |
| P2 gói tự hiện khi agent dừng, đọc được | chờ |
| P3 hook vẫn chạy sau khi vào worktree | chờ |
| P4 gõ lệnh lúc agent đang làm | chờ |
