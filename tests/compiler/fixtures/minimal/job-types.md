# Job types

Loại việc quyết định một việc đi qua stage nào. Bảng chỉ ghi chỗ lệch: stage không ghi ở cột Optional hay Skipped
thì luôn chạy.

## Job types
| Job type | Definition                                              | Optional | Skipped |
|----------|---------------------------------------------------------|----------|---------|
| `quick`  | Việc nhỏ, người duyệt được phép bỏ bước nhận việc riêng. | start    | —       |

## Added artifacts
Artifact thêm của job type đều do máy ghi, Approval `no`, và không ghi ở bảng Output của stage tạo ra nó.

| Job type | Artifact       | Produced by | Consumed by | Description                    |
|----------|----------------|-------------|-------------|--------------------------------|
| `quick`  | extra-evidence | start       | finish      | bằng chứng thêm do máy ghi     |

## Why
- `quick`: việc nhỏ không cần một bước nhận việc riêng; người duyệt duyệt việc bỏ (`INV-001` vẫn áp).
- Không loại nào bỏ `finish`: kết quả nằm ở đó.
