# Đo test bằng đột biến (mutation testing)

Độ phủ nói test **chạy qua** dòng nào. Nó không nói test có **kiểm** dòng đó không. Công cụ đột biến đổi một chi tiết nhỏ trong mã (`>` thành `>=`, bỏ một lời gọi) rồi chạy test: không test nào đỏ thì chỗ đó
chưa được kiểm. `aw` không kèm công cụ nào; bạn khai lệnh, engine đọc báo cáo.

Mục này **không bắt buộc**. Không khai thì không có gì đổi.

## Khai

Thêm một dòng vào bảng `Commands` của `aw/repo.md`, rồi duyệt lại lời khai:

```text
| implement | mutation | `python3 tools/mutate.py *` | `.aw/mutation.json` |
```

- Engine thêm vào cuối lệnh **đường dẫn các file mã production mà thay đổi đã thêm hay sửa**, mỗi file một tham số. Lệnh nên chỉ làm đột biến ở các file đó: chạy cả repo có thể mất hàng giờ.
- Báo cáo phải theo khuôn JSON `mutation-testing-elements` (`schemaVersion` 1 hay 2). Các bản Stryker (JS, .NET, Scala) ghi sẵn khuôn này; công cụ khác thì viết một script nhỏ gọi nó rồi đổi báo cáo.
- Mã thoát của lệnh không quan trọng, miễn có báo cáo đọc được. Hạn giờ là 60 phút.
- Lệnh chạy trong một cây tạm ở đúng commit của thay đổi, đã qua `Worktree setup`, nên không đụng tới worktree của việc.

## Engine làm gì với kết quả

- Chạy một lần cho mỗi phiên bản của thay đổi, ở cuối `implement`, sau khi test xanh.
- Chỉ giữ đột biến ở **dòng mà thay đổi đã thêm hay sửa**. Dòng cũ không tính.
- Còn đột biến sống thì báo cáo rà có **một** phát hiện mức **nên sửa** cho tất cả (kể tối đa 30 chỗ, đủ ở `evidence/mutation.json`). Bạn chọn `sửa` hay `bỏ qua` như mọi phát hiện nên sửa.
- **Không bao giờ chặn.** Lệnh hỏng hay báo cáo sai khuôn thì chỉ có một dòng nói vì sao, ở gói rà và ở báo cáo bạn duyệt. Engine không tự chạy lại cho tới khi thay đổi có phiên bản mới.

Không phải đột biến sống nào cũng đáng sửa: có chỗ đổi mã mà hành vi vẫn y như cũ. Vì vậy người chọn, máy chỉ kể.
