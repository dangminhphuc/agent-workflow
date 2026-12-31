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
| P1 lệnh người gõ tới hook, chữ hiện ra, agent chạy tiếp | đạt (2026-12-26, phiên thật): dòng ghi nguồn hiện ngay, agent tự chạy tiếp. Thử lại 2026-12-27 trên `.pyz` `873a369a…`: vẫn đạt. Buổi 2026-12-27 người không ngồi gõ: agent gõ thay qua PTY (D-222), nên P1 đạt về hook nhưng Task 8 “người gõ” chưa xong. **2026-12-29, người gõ thật, `v2.0.0.dev13`: đạt**, việc tới `done` (`docs/trial/demo/2026-12-29-SP10a-nguoi-go-that.md`) |
| P2 gói tự hiện khi agent dừng, đọc được | hiện đúng (2026-12-26); đọc chưa đủ, sửa ở D-221. Thử lại 2026-12-27: gói plan có điểm xuất phát và nguồn; Q-1 in trọn; design nêu phương án không chọn. Còn cắt lý do rủi ro một dòng (D-221) và một số dòng tiêu chí gói rà. 2026-12-29: người duyệt năm gói liền mà không phải hỏi gói nói gì |
| P3 hook vẫn chạy sau khi vào worktree | chưa thử đúng câu spec (phiên mở ở checkout chính rồi vào worktree). 2026-12-27: checkout chính chỉ có `/aw-start`, gõ `/aw` thì Claude báo lệnh không có; phiên mở sẵn trong worktree thì hook chạy. **2026-12-30: đã có repo mẫu và hướng dẫn, `tests/manual/p3/HUONG-DAN.md`, chờ người chạy (khoảng 10 phút)**. **2026-12-31: đạt (D-257)**, agent chạy thay theo lời người, Claude Code 2.1.358, Haiku, trong container: hook của checkout chính vẫn chạy ở cả hai worktree, `session_id` không đổi, kể cả sau `--continue`; hook của worktree không chạy thêm. Vào worktree nào Claude Code cũng hỏi quyền một lần |
| P4 gõ lệnh lúc agent đang làm | 2026-12-27: Claude xếp lệnh (`Queued · ctrl+x ctrl+s to send now`); hook chạy sau hết lượt, không chạy ngay. Dừng gấp thì bấm Esc trước |
