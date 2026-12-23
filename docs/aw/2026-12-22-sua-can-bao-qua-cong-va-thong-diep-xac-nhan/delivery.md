# Delivery
- Release: no: bản sửa nhỏ của engine, không cần phát hành; gắn thẻ và ghim dòng Engine làm việc riêng của người
- Environment: none

## Rollback

Không phát hành: thay đổi nằm trên nhánh `v2` sau lần merge fast-forward, chưa có thẻ hay GitHub Release nào mang nó (gắn thẻ và ghim dòng `Engine` của `aw/repo.md` là một việc riêng của người). Nếu cần lùi: `git revert` commit merge (hoặc commit của thay đổi) trên `v2` rồi đẩy; engine chạy từ mã nguồn (`pip install -e`) nhận lại bản cũ ngay, repo chạy từ bản `.pyz` không đổi vì chưa có bản phát hành mới. Hai sửa đổi độc lập — cách chọn commit merge nêu trong cảnh báo qua cổng (`merged.find`) và chủ đề commit của `aw confirm rollback` — revert trả về hành vi cũ (cảnh báo nêu commit đã rà khi nhánh việc đã đi tiếp; chủ đề "không phát hành" cả với `Release: yes`). Không dữ liệu hay bản ghi nào đổi dạng; `delivery-result.md` đã ghi giữ nguyên giá trị.
