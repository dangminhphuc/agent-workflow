# Delivery
- Release: none
- Environment: GitHub Release của repo `dangminhphuc/agent-workflow` (nhánh `v2`) gắn với thẻ `v2.0.0.dev9`: hai file `aw.pyz` và `aw.pyz.sha256` do workflow `release.yml` dựng và đính lên đó; repo đích tải đúng bản này qua wrapper `aw/aw.py`. Người nâng phiên bản, ghim sha256 vào `aw/repo.md`, gắn thẻ và đẩy thẻ sau khi merge vào `v2`; máy lấy kết quả qua lệnh `release` đã khai.

## Rollback

Bản phát hành chỉ là thẻ `v2.0.0.dev9` và GitHub Release tương ứng trên GitHub. Thay đổi của việc này đổi đường đi của `aw next` sau merge (việc đã nằm trên nhánh đích đi tiếp qua cổng lời khai đóng vì khác phiên bản engine) và thêm khóa `warnings` vào bản JSON của `aw next`. Engine chỉ lưu file (`state.json`, artifact dưới `docs/aw/`, bản ghi trên nhánh `aw-records`); thay đổi không thêm khóa nào vào `state.json`, không đổi khuôn artifact nào và không đụng hệ thống chạy nào, nên không có dữ liệu nào phải hoàn tác.

Đường lui chỉ đổi trạng thái phát hành: đánh dấu GitHub Release `v2.0.0.dev9` là pre-release (lệnh `release` của repo đọc là đã hoàn tác) hoặc xoá GitHub Release cùng thẻ. Repo đích đã nâng lên bản này thì ghim dòng `Engine` trong `aw/repo.md` về bản trước (`2.0.0.dev8`) là chạy lại bản cũ, vì wrapper luôn tải đúng bản ghi ở dòng đó; bản `v2.0.0.dev8` giữ nguyên trên GitHub. Mã đã merge ở lại trên `v2`: lỗi thấy sau merge thành việc mới bằng `aw start`, không sửa trực tiếp trên nhánh đích. Sau khi lui, người gắn thẻ khác cho bản kế; workflow `release.yml` giữ nguyên.
