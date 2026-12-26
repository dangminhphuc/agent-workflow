# SP10 — kết quả thử hook (spec §9)

Mã thử ở ngoài repo: `~/github/aw_poc_sp10` (cách chạy: `HUONG-DAN.md` của nó). Claude Code 2.1.358, Linux (WSL2).

## Phần tự động, `claude -p` — xong 2026-12-24

| Thử | Kết quả |
|---|---|
| `/aw-approve ZZZZ` (mã sai) | hook chặn; lý do và cả gói hiện ra nguyên văn; agent không được gọi |
| `/aw khoá sau 3 lần, "không phải 5"` | hook nhận đúng từng chữ, kể cả dấu và nháy kép; chữ của engine hiện ra; agent được gọi tiếp |
| `/aw-approve EA79` (mã đúng) | dấu được ghi trong hook; chữ “ĐÃ GHI DUYỆT” hiện ra; agent chạy tiếp luôn, người không phải gõ thêm |
| Hook `Stop` trả `systemMessage` | có hiện, agent không chạy tiếp (tài liệu không nói rõ điều này) |

**Phát hiện 1:** Claude Code chèn tiền tố (`Stop says:`, `UserPromptExpansion says:`) vào **từng dòng** của `systemMessage` nhiều dòng. Chữ trong `reason` khi chặn thì
không bị. Vì vậy `systemMessage` chỉ dùng cho một dòng.

**Phát hiện 2:** hook `Stop` nhận được câu trả lời cuối của agent (`last_assistant_message`). Đã thử: agent trả lời mà thiếu gói thì hook chặn, kèm gói; agent in lại
nguyên văn, engine so khớp và cho dừng. Đạt ở cả hai mô hình đã thử (Haiku, Sonnet), mỗi mô hình một lần. Đây là cách SP10a dùng (D-214).

**Phần P5 đã biết** (đọc luật của `aw guard`, `dev11`): `claude -p` và tool `Skill` bị chặn; `aw person` lọt, SP10a phải chặn.

## Phiên tương tác, người gõ

Người chọn bỏ qua trước khi viết plan (2026-12-24, D-214). Thử ở task cuối của SP10a, trên engine thật.

| # | Kết quả |
|---|---|
| P1 lệnh người gõ tới hook, chữ hiện ra, agent chạy tiếp | đạt (2026-12-26, phiên thật): dòng ghi nguồn hiện ngay, agent tự chạy tiếp |
| P2 gói tự hiện khi agent dừng, đọc được | hiện đúng (2026-12-26); đọc chưa đủ: câu hỏi và quyết định bị cắt, thiếu điểm xuất phát — sửa ở D-221, chưa thử lại bằng phiên thật |
| P3 hook vẫn chạy sau khi vào worktree | chưa thử |
| P4 gõ lệnh lúc agent đang làm | chưa thử |
