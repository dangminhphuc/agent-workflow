# SP10a Task 8 — người gõ thật, một việc từ đầu tới `done` (2026-12-29)

Lần đầu một việc đi trọn vòng mà **người** ngồi gõ, bằng bản phát hành `v2.0.0.dev13`. Dựng từ transcript của phiên, lịch sử git của repo thử và `aw log export`.

## 1. Buổi này là gì

| | |
|---|---|
| Thử điều gì | Người chỉ dùng lệnh `/aw…` trong phiên, từ cài đặt tới merge (D-225, SP10 §9) |
| Việc | Repo thử `kiem_tra_sdt`: bỏ luật số phải kết thúc bằng 9, cấm số có đuôi 00 |
| Người | tự gõ mọi lệnh; một phiên agent khác đứng ngoài, chỉ cách gõ và gợi ý lời giao việc |
| Agent | Claude Code, phiên tương tác; chấm và rà bằng `aw agent claude` thật |
| Kết quả | `step: done`; PR đã merge; clone sạch sau merge: 21/21 test đạt, thử tay mười số đều đúng luật mới |

Chưa thử ở buổi này: `/aw-reject`, câu hỏi mở, nhánh đích có commit mới giữa chừng (`aw sync`), `Release: yes`, việc nhiều task, nhiều người.

## 2. Người đã gõ gì

| Lúc (UTC) | Gõ | Ghi chú |
|---|---|---|
| 15:52 | `/aw-setup` | phiên báo 401, phải `/login` rồi gõ lại |
| 15:57 | `/aw`, `/aw-approve <mã>` | hỏi ở ngoài “nên gõ `/aw` gì?” trước khi duyệt |
| 16:08 | `/aw-start <tên> --target main` | rồi tự mở phiên khác ở worktree, `/login` lần nữa |
| 16:10 | `/aw <việc>` | |
| 16:12, 16:15, 16:17 | `/aw-approve` | work item, yêu cầu, thiết kế |
| 16:22 | `/aw tiep`, rồi `! … reopen breakdown` | **kẹt**; lệnh engine gợi ý chạy là hỏng |
| 16:31 | `/aw-approve` | báo cáo rà |
| 16:33 | `/aw-approve <mã>` | không phát hành, đường lui |
| 16:34 | `! git push …`, `! gh pr create …` | rồi merge trên GitHub |
| 16:35 | `/aw tiếp` | `done` |
| 16:36, 16:37 | “can lam gi tiep theo”, “Task nay da xong chua” | sau khi engine đã nói xong |

**Số đo (`aw stats`, `tools/log_report.py`):** 25 phút, trong đó chờ người 9 phút, chấm và rà 6 phút. Người duyệt năm gói. Chấm, rà ước tính 2,85 USD (8 trên 9 lượt có giá), một nửa là hai lượt rà. Mã đổi hai dòng; PR có 81 commit, 29 file, +1880 −9, phần lớn là hồ sơ ở `docs/aw/`.

## 3. Chỗ vướng

| # | Vướng | Nguyên nhân | Loại |
|---|---|---|---|
| 1 | Kẹt ở `implement`, chờ người 2 phút | `Proof` viết bằng câu văn. `CAP-breakdown-01` chỉ cảnh báo (`breakdown.warn_01`), tới `aw task done` mới chặn. Đã gặp ở buổi 2026-12-27 | lỗi |
| 2 | Lệnh cứu engine in ra không chạy được | `loop.py` in `aw reopen breakdown`, thiếu `--because <mã> <lý do>`. Bước này cũng không cần người: sau đó agent tự mở lại được | lỗi |
| 3 | Báo cáo rà 1 bị từ chối, phải rà lượt hai | tên test có dấu phẩy bị `pointers.split_list` cắt đôi. Agent phải đổi tên test trong mã của người dùng để chiều engine. Đã gặp ở buổi 2026-12-27 | lỗi |
| 4 | Xong rồi mà người vẫn hỏi “xong chưa” hai lần | `done` không nói còn gì phải làm (cập nhật checkout chính, dọn worktree). Hook ở bước `done` vẫn nói “Máy đang chờ người” | lỗi chữ |
| 5 | Phải gõ `! git push`, `! gh pr create` | điểm 6 của D-225 | thiết kế |
| 6 | Phải rời phiên, mở phiên khác ở thư mục khác | điểm 13 của D-225; `/aw-start` không in sẵn lệnh để chép | thiết kế |
| 7 | Remote SSH có mật khẩu khoá thì agent không đẩy được | trang cài đặt chưa nói; phát hiện trước khi agent gặp | tài liệu |
| 8 | Không rõ `/aw` gõ kèm gì; dòng “operation blocked by hook” và “permission denied” trông như lỗi | chữ của Claude Code, engine không đổi được; trang hướng dẫn nên nói | tài liệu |

**Sau buổi này:** vướng 1, 2, 3, 4, 7, 8 đã sửa (D-243), có từ bản phát hành sau `dev13`. Vướng 5 và 6 còn mở.

Điều làm tốt: nguồn ghi đúng từng chữ; agent nhận ra đây là đổi luật đã duyệt, không phải sửa lỗi; yêu cầu tự nêu trường hợp số sai mà có đuôi 00; lượt rà 1 tìm ra một lỗi thật (test dùng số ngẫu nhiên không có hạt giống) và mã đã sửa.

Bốn điểm chờ của D-225: điểm 6 có bằng chứng (vướng 5); điểm 7 gặp một vòng rà thừa, mà nguyên nhân là vướng 3; điểm 13 có gặp nhưng nhẹ (vướng 6); điểm 14 không gặp.
