# SP17 — Giảm giá của `aw sync`: Plan

**Goal:** một commit ở nhánh đích không đụng gì của việc thì không bắt người duyệt lại work item, không bắt chấm lại.

**Architecture:** `aw.moves` xét điều kiện và dời điểm xuất phát; `aw.store` tính phiên bản của `work-item` theo điểm người đã xác nhận; `aw.judge` bỏ qua phán mà lần dời đã bỏ; `aw.sync` chọn đường và in lý do.

**Spec:** `docs/specs/SP17-giam-gia-sync.md` §3 (nấc 1, 2), §8. Quyết định: D-241.

## Review Focus

1. Agent sửa `Base` bằng tay không được giữ dấu duyệt cũ: `test_an_edit_by_hand_still_needs_the_person`.
2. Mỗi điều kiện thiếu thì đi đường cũ, kể cả hai bên sửa cùng file giống hệt nhau: `test_moves.py`, từ `test_what_the_work_rests_on_changed`.
3. Bị dừng giữa merge và lần ghi: lần `aw sync` sau làm nốt: `test_killed_before_the_move_is_recorded`.
4. Phán `fail` hay phán trỏ tới đoạn đã đổi không còn hiệu lực, và lệnh chấm chạy lại được: hai test về phán chấm.
5. `evidence/base.json` bị sửa tay thì `INV-015` chặn.

## Tasks

- [x] 1. Đổi số ở `test_cost_today.py`; viết `test_moves.py`; các test cũ của đường dài chuyển sang file mà task khai.
- [x] 2. `store`: phiên bản của `work-item` theo `confirmed`. `evidence`: đọc `base.json`.
- [x] 3. `moves`: điều kiện, phán chấm, lần dời. `pointers.section`: mục mà `doc:` trỏ tới.
- [x] 4. `judge`, `sync`, `pending`: bỏ phán đã mất hiệu lực, chọn đường, in cho người.
- [x] 5. `interface/`: ba câu người đã đồng ý.
- [x] 6. Hướng dẫn, SP3b, SP4c2, `PROGRESS.md`, `docs/viec-can-nguoi.md`.
- [ ] 7. Merge vào `v2` sau thẻ `v2.0.0.dev13`; vào bản phát hành kế.
