# Design

## DEC-1 — Giữ nháp soạn dỡ khi mở lại lượt rà cùng số
- Serves: REQ-1
- Chosen: A
- Durable: no

### Problem
- `open_round` (`src/aw/review.py:304`) luôn ghi khung mới vào `.aw/draft/<tên>/review/<n>.md`; khi lượt cùng số mở lại (inputs đổi, lượt phải mở lại theo `review.needed`) khung ghi đè nháp đang soạn dỡ của agent một cách im lặng — D-151 phát hiện 4, dính ở lượt 2 và 3 của lần thử repo 1.

### Option A
- Trước khi ghi khung: nháp cùng số đã có thì bỏ qua bước ghi, vẫn ghi entry bằng chứng của lượt với lời nêu rõ "giữ nháp soạn dỡ có sẵn"; khung chỉ ghi khi nháp chưa có. Ưu: mất mát không thể xảy ra; diff nhỏ, một nhánh trong `open_round`, không đổi luật mở lại của `loop`.

### Option B
- Ghi khung ra file riêng (`review/<n>.frame.md`) beside nháp. Nhược: hai file cùng số, agent có thể lưu nhầm file; đường `aw save review/<n>.md` phải đổi thêm.

### Option C
- Ghi đè như cũ nhưng chép nháp cũ sang `review/<n>.bak` trước. Nhược: nội dung ở đường nháp vẫn đổi (chổ agent đang soạn biến mất), thêm file rác trong nháp-dir; "mất" chỉ đổi thành "dời".

## DES-1 — Sửa `open_round` giữ nháp cùng số
- Serves: REQ-1

Sau khi dựng entry bằng chứng, trước `save_files`: nếu file nháp `path(number)` (`ctx.work.draft/review/<n>.md`) đã tồn tại thì bỏ qua `save_files`, và lời của `evidence.save` thành `aw: mở lượt rà <n> (nháp soạn dỡ có sẵn, giữ nguyên)`; ngược lại ghi khung như cũ (`keep_drafts=True, engine=True` giữ nguyên). Không đổi `current`, `rounds`, hay luật mở lại ở `src/aw/loop.py`. Unit kiểm thêm ở `tests/engine/test_review.py`: (1) nháp có sẵn giữ nguyên từng byte và lời bằng chứng nêu rõ giữ; (2) nháp chưa có thì khung được ghi như cũ.

## Existing code

- `src/aw/review.py` — `open_round` (dòng 304-339): dựng khung qua `_frame`, ghi entry vào `evidence/review.json`, rồi `save_files(..., keep_drafts=True, engine=True)` vào đường `path(number)` (do `review_path` sinh).
- `src/aw/loop.py` — dòng 717 gọi `review.open_round(ctx)` khi `review.needed(ctx)`; vòng rà đọc lượt bằng `review.current(ctx)`.

## Knowledge

- D-151 phát hiện 4 (nguồn của việc, `src:1.2`); spec `docs/specs/SP4c1-verify.md` §5.2 — chín bước của lượt rà.

## Trust boundaries

Nháp `review/<n>.md` là chữ của agent, phải qua `aw save` và lượt chấm trước khi thành báo cáo đã lưu; thay đổi này không cho nháp rời thư mục nháp hay rời đường máy chặn (`aw guard` ở `verify` chỉ cho ghi `review/<n>.md` trong nháp).
