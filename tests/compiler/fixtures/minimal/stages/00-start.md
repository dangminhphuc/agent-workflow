# Stage: start

## Definition
Nhận một việc vào quy trình và ghi lại thành `brief` cho người duyệt xác nhận.
Thiếu stage này thì `finish` không biết phải làm gì.

## Input
| Artifact | Required | Used for                                                  |
|----------|----------|-----------------------------------------------------------|
| result   | no       | kết quả của lần chạy trước, nếu có; vòng lặp từ `finish`  |

## Output
| Artifact | Approval | Description                                  |
|----------|----------|----------------------------------------------|
| brief    | yes      | mô tả ngắn của việc, người duyệt xác nhận    |

## Capabilities

### CAP-start-01 — Người duyệt xác nhận mô tả việc
- Rule: người duyệt đọc `brief` và xác nhận nó nói đúng việc cần làm.
- Judged by: human
- Artifact: brief
- Fail example: agent chuyển sang `finish` khi người duyệt chưa xác nhận.
- Pass example: người duyệt đọc mô tả, ghi "đúng việc" rồi mới sang `finish`.

### CAP-start-02 — Mô tả việc không rỗng
- Rule: `brief` có ít nhất một câu mô tả việc.
- Judged by: machine
- Artifact: brief
- Fail example: mô tả việc chỉ có tiêu đề, không có câu nào.

## Not in this stage
- Làm việc — thuộc `finish`.
- Xếp ưu tiên giữa các việc — ngoài quy trình.

## Rationale
- Đã loại: bỏ người duyệt ở stage này — việc sai đi thẳng vào `finish`.
- Đã loại: agent tự chép mô tả từ nguồn — chỗ suy đoán lọt vào mà trông như nguồn.
