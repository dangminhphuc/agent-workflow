# Stage: finish

## Definition
Làm việc theo `brief` đã duyệt và ghi lại `result`.

## Input
| Artifact       | Required | Used for                                   |
|----------------|----------|--------------------------------------------|
| brief          | yes      | việc cần làm, đã được người duyệt xác nhận |
| extra-evidence | no       | bằng chứng thêm của việc `quick`           |

## Output
| Artifact | Approval | Description        |
|----------|----------|--------------------|
| result   | no       | kết quả của việc   |

## Capabilities

### CAP-finish-01 — Kết quả khớp mô tả việc
- Rule: `result` làm đúng điều mô tả việc đã duyệt nói, không thêm không bớt.
- Judged by: agent
- Artifact: result
- Fail example: kết quả làm một việc khác với điều người duyệt đã xác nhận.

## Not in this stage
- Sửa mô tả việc — quay lại `start`, người duyệt xác nhận lại.

## Rationale
- Đã loại: người duyệt duyệt cả `result` — một agent khác phán là đủ cho việc nhỏ.
