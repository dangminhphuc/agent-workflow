# Delivery
- Release: none
- Environment: tuỳ chọn — không phát hành; merge thẳng vào nhánh đích

## Rollback

Merge là fast-forward trên `trial-target`; hoàn tác bằng `git revert` của commit merge (mã thuần engine — một bước lọc chuỗi trong `_typed`, không có di trú dữ liệu hay cấu hình cần lùi). Nháp review và test tái hiện ở nhánh việc giữ nguyên làm bằng chứng.
