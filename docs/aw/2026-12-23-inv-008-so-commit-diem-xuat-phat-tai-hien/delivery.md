# Delivery
- Release: no: bản sửa nhỏ của engine, không cần phát hành; gắn thẻ và ghim là việc riêng của người
- Environment: none

## Rollback

Không phát hành: thay đổi nằm trên nhánh `v2` sau lần merge fast-forward, chưa có thẻ hay GitHub Release nào mang nó (gắn thẻ và ghim dòng `Engine` của `aw/repo.md` là việc riêng của người; bản `v2.0.0.dev10` đã phát hành trước đó không chứa thay đổi này). Nếu cần lùi: `git revert` commit merge (hoặc commit của thay đổi) trên `v2` rồi đẩy; engine chạy từ mã nguồn nhận lại bản cũ ngay, repo chạy từ bản `.pyz` không đổi vì chưa có bản phát hành mới. Lùi trả về hành vi cũ: INV-008 không so commit của bản ghi tái hiện với điểm xuất phát (một bản ghi chạy ở điểm xuất phát cũ vẫn được tính sau `aw sync`); câu luật và hai spec về câu cũ. Không dữ liệu hay bản ghi nào đổi dạng: `reproduction.json` đã ghi `base.commit` từ trước, chỉ được đọc thêm.
