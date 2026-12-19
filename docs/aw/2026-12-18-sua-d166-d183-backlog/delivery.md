# Delivery
- Release: no: mã của việc đã phát hành v2.0.0.dev8 ở chuỗi 1; lượt này chỉ mang hồ sơ sau sync
- Environment: GitHub Release của repo `agent-workflow-v2` gắn với thẻ `v2.0.0.dev8` (người gắn thẻ và tạo Release sau khi merge vào `v2`; máy lấy kết quả qua lệnh `release` đã khai). Thí nghiệm cho OPS-1/D-182: người tạo GitHub Release bằng tay NGAY SAU khi đẩy thẻ, trước khi workflow chạy tới bước publish — workflow phải nhận Release đã có và `gh release upload --clobber` thay vì vỡ.

## Rollback

Bản phát hành chỉ là thẻ `v2.0.0.dev8` và GitHub Release tương ứng trên GitHub; thay đổi không đụng hệ thống chạy nào và không đổi dữ liệu nào, nên đường lui chỉ đổi trạng thái phát hành: đánh dấu GitHub Release đó là pre-release (máy đọc là đã hoàn tác) hoặc xoá GitHub Release cùng thẻ; không cần hoàn tác dữ liệu. Sau khi lui, người có thể xoá nhánh/thẻ và hợp đồng phát hành giữ nguyên cho bản kế.
